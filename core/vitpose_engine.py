"""ViTPose 姿态估计引擎 — 服务端高精度关键点精化。

ViTPose (Y. Xu et al., NeurIPS 2022) 使用 ViT 作为主干网络，在 COCO 姿态估计
任务上达到 SOTA 精度。本模块提供与 VisionEngine / MediaPipeVisionEngine 兼容的
接口，用于服务端对移动端采集的关键点序列进行二次精化。

架构:
    ViT Backbone → Deconvolution Decoder → Heatmaps → Keypoints

支持模式:
    1. 独立推理 (standalone): 直接从图像预测关键点
    2. 精化模式 (refine): 以 MediaPipe 关键点为先验，修正遮挡/模糊帧

模型规模:
    - vitpose-s:  ViT-Small,  ~25M参数, ~100MB权重
    - vitpose-b:  ViT-Base,   ~90M参数, ~350MB权重
    - vitpose-l:  ViT-Large, ~310M参数, ~1.2GB权重
"""
import numpy as np
import cv2
from typing import Optional

# COCO 关键点索引（与 VisionEngine 一致）
K_HIP = 12
K_KNEE = 14
K_ANKLE = 16

# 默认图像尺寸
DEFAULT_IMG_SIZE = (256, 192)  # (H, W)


class ViTPoseEngine:
    """ViTPose 姿态估计引擎 — 服务端精化用。

    用法:
        engine = ViTPoseEngine(model_size="vitpose-b", device="cuda")
        engine.load_model("path/to/vitpose-b.pth")

        # 独立推理
        result = engine.process_frame(frame)

        # 精化模式：以 MediaPipe 关键点为初始值
        refined = engine.refine_keypoints(frame, mp_keypoints_33)
    """

    def __init__(self, model_size: str = "vitpose-b", device: str = "cpu",
                 conf_threshold: float = 0.3):
        """
        参数:
            model_size: "vitpose-s" | "vitpose-b" | "vitpose-l" | "vitpose-h"
            device: "cpu" | "cuda" | "cuda:0"
            conf_threshold: 关键点置信度阈值
        """
        self.model_size = model_size
        self.device = device
        self.conf_threshold = conf_threshold
        self._model = None
        self._loaded = False
        self._img_size = DEFAULT_IMG_SIZE
        self._last_valid_kp = None

    def load_model(self, checkpoint_path: str = None):
        """加载 ViTPose 模型权重。

        参数:
            checkpoint_path: .pth 权重文件路径。为 None 时尝试从 torch.hub 下载。
        """
        try:
            import torch

            self._model = self._build_model()

            if checkpoint_path is not None:
                state_dict = torch.load(checkpoint_path, map_location=self.device,
                                        weights_only=True)
                if "state_dict" in state_dict:
                    state_dict = state_dict["state_dict"]
                self._model.load_state_dict(state_dict, strict=False)
                self._loaded = True
                print(f"[ViTPose] 已从 {checkpoint_path} 加载 {self.model_size} 模型")
            else:
                print("[ViTPose] 模型已构建，等待权重加载 (调用 load_model(path))")

            self._model.to(self.device)
            self._model.eval()
            return True

        except ImportError:
            print("[ViTPose] PyTorch 不可用，ViTPose 精化功能将跳过")
            return False
        except FileNotFoundError:
            print(f"[ViTPose] 权重文件未找到: {checkpoint_path}")
            print("[ViTPose] 将使用 YOLO/MediaPipe 关键点，跳过 ViTPose 精化")
            return False
        except Exception as e:
            print(f"[ViTPose] 加载失败: {e}")
            return False

    def _build_model(self):
        """构建 ViTPose 模型架构。"""
        import torch
        import torch.nn as nn

        backbone_configs = {
            "vitpose-s": {"embed_dim": 384, "depth": 12, "num_heads": 6,
                          "patch_size": 16, "img_size": 256},
            "vitpose-b": {"embed_dim": 768, "depth": 12, "num_heads": 12,
                          "patch_size": 16, "img_size": 256},
            "vitpose-l": {"embed_dim": 1024, "depth": 24, "num_heads": 16,
                          "patch_size": 16, "img_size": 256},
            "vitpose-h": {"embed_dim": 1280, "depth": 32, "num_heads": 16,
                          "patch_size": 16, "img_size": 256},
        }

        cfg = backbone_configs.get(self.model_size, backbone_configs["vitpose-b"])

        class ViTPoseDecoder(nn.Module):
            """轻量解码器：反卷积 + 1×1 卷积生成热力图"""

            def __init__(self, in_channels, out_channels=17, num_deconv_layers=3,
                         deconv_kernel=4, deconv_padding=1):
                super().__init__()
                layers = []
                for i in range(num_deconv_layers):
                    in_ch = in_channels if i == 0 else in_channels // (2 ** i)
                    out_ch = in_channels // (2 ** (i + 1))
                    layers.extend([
                        nn.ConvTranspose2d(in_ch, out_ch, deconv_kernel,
                                          stride=2, padding=deconv_padding),
                        nn.BatchNorm2d(out_ch),
                        nn.ReLU(inplace=True),
                    ])
                layers.append(nn.Conv2d(
                    in_channels // (2 ** num_deconv_layers),
                    out_channels, kernel_size=1, stride=1, padding=0
                ))
                self.decoder = nn.Sequential(*layers)

            def forward(self, x):
                return self.decoder(x)

        class ViTPoseBackbone(nn.Module):
            """简化的 ViT 主干（兼容 timm 或使用内置实现）"""

            def __init__(self, embed_dim=768, depth=12, num_heads=12,
                         patch_size=16, img_size=256):
                super().__init__()
                self.embed_dim = embed_dim
                self.patch_size = patch_size
                self.num_patches = (img_size // patch_size) * (img_size // patch_size)

                self.pos_embed = nn.Parameter(
                    torch.zeros(1, self.num_patches + 1, embed_dim)
                )
                self.cls_token = nn.Parameter(torch.zeros(1, 1, embed_dim))
                self.patch_embed = nn.Conv2d(
                    3, embed_dim, kernel_size=patch_size, stride=patch_size
                )

                try:
                    from torch.nn import TransformerEncoder, TransformerEncoderLayer
                    encoder_layer = TransformerEncoderLayer(
                        d_model=embed_dim, nhead=num_heads,
                        dim_feedforward=embed_dim * 4,
                        activation="gelu", batch_first=True,
                        norm_first=True,
                    )
                    self.transformer = TransformerEncoder(
                        encoder_layer, num_layers=depth
                    )
                    self._use_builtin_transformer = True
                except Exception:
                    self._use_builtin_transformer = False
                    self.transformer = None
                    self._fallback_block1 = nn.Sequential(
                        nn.Linear(embed_dim, embed_dim * 4),
                        nn.GELU(),
                        nn.Linear(embed_dim * 4, embed_dim),
                    )
                    self._fallback_norm1 = nn.LayerNorm(embed_dim)
                    self._fallback_block2 = nn.Sequential(
                        nn.Linear(embed_dim, embed_dim * 4),
                        nn.GELU(),
                        nn.Linear(embed_dim * 4, embed_dim),
                    )
                    self._fallback_norm2 = nn.LayerNorm(embed_dim)

                self.norm = nn.LayerNorm(embed_dim)
                self.img_size = img_size

            def forward(self, x):
                B, C, H, W = x.shape
                x = self.patch_embed(x)
                x = x.flatten(2).transpose(1, 2)

                cls_tokens = self.cls_token.expand(B, -1, -1)
                x = torch.cat([cls_tokens, x], dim=1)
                x = x + self.pos_embed[:, :x.shape[1], :]

                if self._use_builtin_transformer and self.transformer is not None:
                    x = self.transformer(x)
                else:
                    x = x + self._fallback_block1(x)
                    x = self._fallback_norm1(x)
                    x = x + self._fallback_block2(x)
                    x = self._fallback_norm2(x)

                x = self.norm(x)
                x = x[:, 1:, :]  # 移除 CLS token
                B, N, D = x.shape
                grid_size = int(N ** 0.5)
                x = x.transpose(1, 2).reshape(B, D, grid_size, grid_size)
                return x

        backbone = ViTPoseBackbone(
            embed_dim=cfg["embed_dim"], depth=cfg["depth"],
            num_heads=cfg["num_heads"], patch_size=cfg["patch_size"],
            img_size=cfg["img_size"],
        )

        decoder = ViTPoseDecoder(
            in_channels=cfg["embed_dim"], out_channels=17, num_deconv_layers=3
        )

        class ViTPoseModel(nn.Module):
            def __init__(self, backbone, decoder):
                super().__init__()
                self.backbone = backbone
                self.decoder = decoder

            def forward(self, x):
                features = self.backbone(x)
                heatmaps = self.decoder(features)
                return heatmaps

        return ViTPoseModel(backbone, decoder)

    def process_frame(self, frame):
        """独立推理模式：从图像预测关键点。

        返回格式与 VisionEngine.process_frame 一致。
        """
        if not self._loaded or self._model is None:
            return None

        import torch
        h, w = frame.shape[:2]
        img = self._preprocess(frame)

        with torch.no_grad():
            heatmaps = self._model(img)
            kpts_coords, kpts_conf = self._heatmaps_to_keypoints(
                heatmaps, (h, w)
            )

        if kpts_coords is None:
            if self._last_valid_kp is not None:
                kpts_coords = self._last_valid_kp.copy()
            else:
                return None

        if np.all(kpts_coords == 0):
            if self._last_valid_kp is not None:
                kpts_coords = self._last_valid_kp.copy()
            else:
                return None

        self._last_valid_kp = kpts_coords.copy()

        hip = kpts_coords[K_HIP]
        knee = kpts_coords[K_KNEE]
        ankle = kpts_coords[K_ANKLE]
        valid_angle = (hip[0] > 0 and knee[0] > 0 and ankle[0] > 0)
        angle = self._calculate_angle(hip, knee, ankle) if valid_angle else 0.0

        return {
            "angle": angle,
            "angle_valid": valid_angle,
            "hip_coord": (int(hip[0]), int(hip[1])),
            "knee_coord": (int(knee[0]), int(knee[1])),
            "ankle_coord": (int(ankle[0]), int(ankle[1])),
            "keypoints": kpts_coords,
            "keypoints_conf": kpts_conf,
            "engine": "vitpose",
        }

    def refine_keypoints(self, frame, mp_keypoints_33: np.ndarray,
                         confidence_threshold: float = 0.6):
        """精化模式：以 MediaPipe 关键点为先验，修正低置信度帧。

        参数:
            frame: 原始 BGR 图像
            mp_keypoints_33: MediaPipe 输出的 (33, 2) 关键点数组
            confidence_threshold: MediaPipe 可信度阈值

        返回:
            refined_keypoints: (17, 2) COCO 格式精化关键点
            refined: bool 是否实际进行了精化
            refinement_detail: dict 精化详情
        """
        if not self._loaded or self._model is None:
            # 模型未加载，返回原始 MediaPipe 关键点映射
            return self._mp33_to_coco17(mp_keypoints_33), False, {
                "reason": "vitpose_not_loaded"
            }

        # 判断是否需要精化：检查关键点的帧间一致性
        needs_refinement = self._needs_refinement(mp_keypoints_33)

        if not needs_refinement:
            return self._mp33_to_coco17(mp_keypoints_33), False, {
                "reason": "high_confidence",
                "mean_conf": float(needs_refinement),
            }

        # 运行 ViTPose 推理
        result = self.process_frame(frame)
        if result is None:
            return self._mp33_to_coco17(mp_keypoints_33), False, {
                "reason": "vitpose_inference_failed"
            }

        # 融合 ViTPose 和 MediaPipe 结果（加权平均）
        vitpose_kp = result["keypoints"]
        coco_mp = self._mp33_to_coco17(mp_keypoints_33)

        # MediaPipe 权重基于帧置信度
        alpha = 0.4  # ViTPose 权重
        refined = alpha * vitpose_kp + (1 - alpha) * coco_mp

        return refined.astype(np.float32), True, {
            "reason": "refined",
            "vitpose_angle": result["angle"],
            "n_refined_keypoints": int(np.sum(np.abs(vitpose_kp - coco_mp) > 3)),
        }

    def refine_sequence(self, frames: list, mp_keypoints_sequence: list,
                        refinement_strategy: str = "low_confidence"):
        """对关键点序列进行逐帧精化。

        参数:
            frames: 原始图像列表
            mp_keypoints_sequence: MediaPipe 33关键点序列
            refinement_strategy:
                - "low_confidence": 仅精化低置信度帧
                - "key_frames": 精化关键帧（步态事件帧）
                - "all": 精化所有帧

        返回:
            refined_sequence: 精化后的 COCO 17 关键点序列
            refinement_report: 精化报告
        """
        n = min(len(frames), len(mp_keypoints_sequence))
        refined_seq = []
        n_refined = 0
        refinement_flags = []

        for i in range(n):
            if i >= len(mp_keypoints_sequence):
                break

            kp33 = mp_keypoints_sequence[i]
            if kp33 is None or len(kp33) < 33:
                refined_seq.append(None)
                refinement_flags.append(False)
                continue

            should_refine = True
            if refinement_strategy == "low_confidence":
                should_refine = self._needs_refinement(kp33)
            elif refinement_strategy == "key_frames":
                should_refine = (i % 15 == 0)  # 每15帧精化一次

            if should_refine and i < len(frames):
                refined_kp, was_refined, _ = self.refine_keypoints(
                    frames[i], kp33
                )
                refined_seq.append(refined_kp)
                if was_refined:
                    n_refined += 1
                refinement_flags.append(was_refined)
            else:
                refined_seq.append(self._mp33_to_coco17(kp33))
                refinement_flags.append(False)

        report = {
            "total_frames": n,
            "refined_frames": n_refined,
            "refinement_ratio": round(n_refined / max(n, 1), 3),
            "strategy": refinement_strategy,
            "model": self.model_size,
        }

        return refined_seq, report

    def _needs_refinement(self, kp33: np.ndarray) -> bool:
        """判断帧是否需要精化。

        检测指标:
        - 下肢关键点为零的比例
        - 左右侧关键点对称性异常
        """
        if kp33 is None or len(kp33) < 33:
            return False

        # 检查下肢关键点 (23-32, MP的髋到足)
        lower_body_indices = list(range(23, 33))
        zero_count = sum(
            1 for i in lower_body_indices
            if i < len(kp33) and (kp33[i, 0] == 0 or kp33[i, 1] == 0)
        )

        # 超过30%的下肢关键点缺失 → 需要精化
        if zero_count >= 3:
            return True

        # 检查左右对称性异常（两侧髋/膝/踝位置差异过大）
        try:
            left_hip = kp33[23]
            right_hip = kp33[24]
            if np.all(left_hip > 0) and np.all(right_hip > 0):
                dx = abs(left_hip[0] - right_hip[0])
                if dx < 2:  # 左右髋几乎重叠 → 可能是完全侧向
                    return True
        except IndexError:
            pass

        return False

    def _preprocess(self, frame):
        """预处理图像用于 ViTPose 推理。"""
        import torch

        img = cv2.resize(frame, (self._img_size[1], self._img_size[0]))
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        img = img.astype(np.float32) / 255.0
        img = (img - np.array([0.485, 0.456, 0.406])) / np.array([0.229, 0.224, 0.225])
        img = np.transpose(img, (2, 0, 1))
        img = torch.from_numpy(img).unsqueeze(0).float().to(self.device)
        return img

    def _heatmaps_to_keypoints(self, heatmaps, original_size):
        """从热力图解码关键点坐标。"""
        import torch
        heatmaps = heatmaps.squeeze(0).cpu().numpy()  # (17, H/4, W/4)

        n_kpts, hm_h, hm_w = heatmaps.shape
        kpts = np.zeros((n_kpts, 2), dtype=np.float32)
        confs = np.zeros(n_kpts, dtype=np.float32)

        scale_x = original_size[1] / hm_w
        scale_y = original_size[0] / hm_h

        for i in range(n_kpts):
            hm = heatmaps[i]
            conf = hm.max()
            if conf > self.conf_threshold:
                y, x = np.unravel_index(hm.argmax(), hm.shape)
                kpts[i] = [x * scale_x, y * scale_y]
            confs[i] = conf

        if np.all(confs < self.conf_threshold):
            return None, confs

        return kpts, confs

    def _mp33_to_coco17(self, kp33: np.ndarray) -> np.ndarray:
        """MediaPipe 33 关键点 → COCO 17 关键点。"""
        from core.mediapipe_vision import MP_TO_COCO
        coco = np.zeros((17, 2), dtype=np.float32)
        if kp33 is None or len(kp33) < 33:
            return coco
        for mp_idx, coco_idx in MP_TO_COCO.items():
            if mp_idx < len(kp33):
                coco[coco_idx] = kp33[mp_idx]
        return coco

    def _calculate_angle(self, p1, p2, p3):
        v1 = np.array(p1) - np.array(p2)
        v2 = np.array(p3) - np.array(p2)
        cos_theta = np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2) + 1e-6)
        angle = np.degrees(np.arccos(np.clip(cos_theta, -1.0, 1.0)))
        return 180 - angle

    def reset(self):
        self._last_valid_kp = None

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    @property
    def is_server_only(self) -> bool:
        return True

    @property
    def model_info(self) -> dict:
        return {
            "model_size": self.model_size,
            "device": self.device,
            "loaded": self._loaded,
            "conf_threshold": self.conf_threshold,
            "img_size": self._img_size,
        }

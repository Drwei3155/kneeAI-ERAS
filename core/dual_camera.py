import cv2
import numpy as np
import json

class DualCameraCalibrator:
    """双摄像头立体标定 — 基于 OpenCV Zhang 2000 方法
    Zhang Z. (2000) A flexible new technique for camera calibration.
    IEEE TPAMI, 22(11):1330-1334. DOI: 10.1109/34.888718
    棋盘格(9×6), 方格25mm, 最少5对图像
    """
    def __init__(self):
        self.cal_A = None
        self.cal_B = None
        self.R = None
        self.T = None
        self.is_calibrated = False

    def calibrate_from_images(self, images_a, images_b, board=(9,6), square_size=25.0):
        criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.001)
        objp = np.zeros((board[0]*board[1], 3), np.float32)
        objp[:, :2] = np.mgrid[0:board[0], 0:board[1]].T.reshape(-1, 2) * square_size

        obj_pts, img_pts_a, img_pts_b = [], [], []
        h, w = None, None

        for img_a, img_b in zip(images_a, images_b):
            gray_a = cv2.cvtColor(img_a, cv2.COLOR_BGR2GRAY)
            gray_b = cv2.cvtColor(img_b, cv2.COLOR_BGR2GRAY)
            if h is None:
                h, w = gray_a.shape

            ret_a, corners_a = cv2.findChessboardCorners(gray_a, board)
            ret_b, corners_b = cv2.findChessboardCorners(gray_b, board)

            if ret_a and ret_b:
                corners_a = cv2.cornerSubPix(gray_a, corners_a, (11,11), (-1,-1), criteria)
                corners_b = cv2.cornerSubPix(gray_b, corners_b, (11,11), (-1,-1), criteria)
                obj_pts.append(objp)
                img_pts_a.append(corners_a)
                img_pts_b.append(corners_b)

        if len(obj_pts) < 5:
            return False

        ret_a, K_a, dist_a, rvecs_a, tvecs_a = cv2.calibrateCamera(obj_pts, img_pts_a, (w,h), None, None)
        ret_b, K_b, dist_b, rvecs_b, tvecs_b = cv2.calibrateCamera(obj_pts, img_pts_b, (w,h), None, None)

        _, _, _, _, _, R, T, E, F = cv2.stereoCalibrate(
            obj_pts, img_pts_a, img_pts_b,
            K_a, dist_a, K_b, dist_b, (w,h),
            flags=cv2.CALIB_FIX_INTRINSIC
        )

        self.cal_A = (K_a, dist_a)
        self.cal_B = (K_b, dist_b)
        self.R = R
        self.T = T
        self.is_calibrated = True
        return True

    def load_calibration(self, cal_file):
        try:
            with open(cal_file) as f:
                d = json.load(f)
            self.cal_A = (np.array(d["K_a"]), np.array(d["dist_a"]))
            self.cal_B = (np.array(d["K_b"]), np.array(d["dist_b"]))
            self.R = np.array(d["R"])
            self.T = np.array(d["T"])
            self.is_calibrated = True
            return True
        except:
            return False

    def save_calibration(self, cal_file):
        if not self.is_calibrated:
            return
        K_a, dist_a = self.cal_A
        K_b, dist_b = self.cal_B
        with open(cal_file, "w") as f:
            json.dump({
                "K_a": K_a.tolist(), "dist_a": dist_a.tolist(),
                "K_b": K_b.tolist(), "dist_b": dist_b.tolist(),
                "R": self.R.tolist(), "T": self.T.tolist()
            }, f)

    def triangulate_points(self, pts_a, pts_b):
        if not self.is_calibrated:
            return np.zeros((len(pts_a), 3))

        K_a, dist_a = self.cal_A
        K_b, dist_b = self.cal_B

        pts_a_ud = cv2.undistortPoints(pts_a.reshape(-1,1,2).astype(np.float32), K_a, dist_a, P=K_a)
        pts_b_ud = cv2.undistortPoints(pts_b.reshape(-1,1,2).astype(np.float32), K_b, dist_b, P=K_b)

        P_a = K_a @ np.hstack([np.eye(3), np.zeros((3,1))])
        P_b = K_b @ np.hstack([self.R, self.T])

        pts4d = cv2.triangulatePoints(P_a, P_b,
                                        pts_a_ud.reshape(2,-1),
                                        pts_b_ud.reshape(2,-1))
        pts3d = (pts4d[:3] / pts4d[3]).T
        return pts3d

    def compute_3d_knee_angle(self, hip3d, knee3d, ankle3d):
        v1 = hip3d - knee3d
        v2 = ankle3d - knee3d
        n1, n2 = np.linalg.norm(v1), np.linalg.norm(v2)
        if n1 < 1e-6 or n2 < 1e-6:
            return 0.0
        cos_val = np.dot(v1, v2) / (n1 * n2)
        return 180.0 - np.degrees(np.arccos(np.clip(cos_val, -1, 1)))
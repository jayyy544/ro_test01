#!/usr/bin/env python3
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import String
import cv2
from cv_bridge import CvBridge
import mediapipe as mp
from collections import deque
import time
import numpy as np


class SkeletonNode(Node):
    def __init__(self):
        super().__init__('skeleton_node')

        # ===== 参数 =====
        self.declare_parameter('depth_threshold', 50.0)
        self.declare_parameter('wave_changes', 3)

        self.depth_threshold = self.get_parameter('depth_threshold').value
        self.wave_changes = self.get_parameter('wave_changes').value

        # ===== ROS =====
        self.create_subscription(Image, '/camera/color/image_raw', self.image_callback, 10)
        self.create_subscription(Image, '/camera/depth/image_raw', self.depth_callback, 10)
        self.publisher = self.create_publisher(String, '/detected_action', 10)

        self.bridge = CvBridge()
        self.depth_frame = None

        # ===== MediaPipe =====
        self.mp_pose = mp.solutions.pose
        self.pose = self.mp_pose.Pose()

        # ===== 状态 =====
        self.state = "IDLE"
        self.state_start_time = time.time()

        # ===== 防抖 =====
        self.r_hand_up_count = 0
        self.l_hand_up_count = 0
        self.wave_count = 0
        self.l_wave_count = 0
        self.handshake_count = 0

        # ===== 历史 =====
        self.r_history = deque(maxlen=20)
        self.l_history = deque(maxlen=20)
        self.depth_history = deque(maxlen=10)

        self.get_logger().info("Final FULL stable node started.")

    # ================== 深度 ==================
    def depth_callback(self, msg):
        try:
            self.depth_frame = self.bridge.imgmsg_to_cv2(msg, 'passthrough')
        except:
            self.depth_frame = None

    # ================== 挥手检测 ==================
    def is_waving(self, history):
        if len(history) < 15:
            return False

        changes = 0
        for i in range(2, len(history)):
            if (history[i] - history[i-1]) * (history[i-1] - history[i-2]) < 0:
                changes += 1

        return changes >= self.wave_changes

    # ================== 握手检测（改进版） ==================
    def is_handshake(self, wrist, frame_shape):
        if self.depth_frame is None:
            return False

        h, w = frame_shape[:2]
        px = int(wrist.x * w)
        py = int(wrist.y * h)

        if px < 2 or py < 2 or px >= w-2 or py >= h-2:
            return False

        # 👉 区域平均（抗噪）
        region = self.depth_frame[py-2:py+3, px-2:px+3]
        valid = region[region > 0]

        if len(valid) == 0:
            return False

        depth = float(valid.mean())

        self.depth_history.append(depth)

        if len(self.depth_history) == 10:
            dz = self.depth_history[0] - self.depth_history[-1]

            if dz > self.depth_threshold:
                if abs(wrist.x - 0.5) < 0.2:
                    return True

        return False

    # ================== 状态切换 ==================
    def set_state(self, new_state):
        self.state = new_state
        self.state_start_time = time.time()

    # ================== 状态更新 ==================
    def update_state(self, r_wrist, r_shoulder, l_wrist, l_shoulder, frame):

        # ===== 更新轨迹 =====
        self.r_history.append(r_wrist.x)
        self.l_history.append(l_wrist.x)

        # ===== 手抬起（双手防抖）=====
        if r_wrist.y < r_shoulder.y:
            self.r_hand_up_count += 1
        else:
            self.r_hand_up_count = 0

        if l_wrist.y < l_shoulder.y:
            self.l_hand_up_count += 1
        else:
            self.l_hand_up_count = 0

        r_hand_up = self.r_hand_up_count > 3
        l_hand_up = self.l_hand_up_count > 3

        # ===== 动作检测 =====
        r_wave = self.is_waving(self.r_history) and r_hand_up
        l_wave = self.is_waving(self.l_history) and l_hand_up
        handshake = self.is_handshake(r_wrist, frame.shape) and r_hand_up

        # ===== 防抖计数 =====
        self.wave_count = self.wave_count + 1 if r_wave else 0
        self.l_wave_count = self.l_wave_count + 1 if l_wave else 0

        if handshake:
            self.handshake_count += 2   # 👉 加权
        else:
            self.handshake_count = 0

        # ===== 状态机 =====
        if self.state == "IDLE":
            if r_hand_up or l_hand_up:
                self.set_state("HAND_UP")

        elif self.state == "HAND_UP":

            # 👉 优先级：Handshake > Wave
            if self.handshake_count > 2:
                self.set_state("HANDSHAKE")
                return "Handshake"

            if self.wave_count > 2:
                self.set_state("WAVING")
                return "Right Hand Wave"

            if self.l_wave_count > 2:
                self.set_state("WAVING")
                return "Left Hand Wave"

            if not (r_hand_up or l_hand_up):
                self.set_state("IDLE")

        elif self.state == "WAVING":
            if time.time() - self.state_start_time < 0.5:
                return "Waving"

            if not (r_hand_up or l_hand_up):
                self.set_state("IDLE")

        elif self.state == "HANDSHAKE":
            if time.time() - self.state_start_time < 0.5:
                return "Handshake"

            if not r_hand_up:
                self.set_state("IDLE")

        return None

    # ================== 主回调 ==================
    def image_callback(self, msg):
        frame = self.bridge.imgmsg_to_cv2(msg, 'bgr8')

        try:
            results = self.pose.process(frame)
        except Exception as e:
            self.get_logger().error(f"Pose error: {e}")
            return

        # ===== 无人处理 =====
        if not results.pose_landmarks:
            self.set_state("IDLE")
            self.r_history.clear()
            self.l_history.clear()
            self.depth_history.clear()
            return

        # ===== 画骨架 =====
        mp.solutions.drawing_utils.draw_landmarks(
            frame,
            results.pose_landmarks,
            mp.solutions.pose.POSE_CONNECTIONS
        )

        landmarks = results.pose_landmarks.landmark

        r_wrist = landmarks[self.mp_pose.PoseLandmark.RIGHT_WRIST.value]
        r_shoulder = landmarks[self.mp_pose.PoseLandmark.RIGHT_SHOULDER.value]

        l_wrist = landmarks[self.mp_pose.PoseLandmark.LEFT_WRIST.value]
        l_shoulder = landmarks[self.mp_pose.PoseLandmark.LEFT_SHOULDER.value]

        action = self.update_state(r_wrist, r_shoulder, l_wrist, l_shoulder, frame)

        if action:
            msg_out = String()
            msg_out.data = action
            self.publisher.publish(msg_out)

            self.get_logger().info(f"Detected Action: {action}")

            cv2.putText(frame, action, (50, 50),
                        cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)

        # ===== 显示状态 =====
        cv2.putText(frame, f"State: {self.state}", (50, 100),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 0), 2)

        cv2.imshow("Skeleton", frame)
        if cv2.waitKey(1) & 0xFF == 27:
            rclpy.shutdown()


def main(args=None):
    rclpy.init(args=args)
    node = SkeletonNode()
    rclpy.spin(node)
    node.destroy_node()
    cv2.destroyAllWindows()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
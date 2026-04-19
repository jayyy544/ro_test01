#!/usr/bin/env python3
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import String
import cv2
from cv_bridge import CvBridge
import mediapipe as mp
from collections import deque
import numpy as np


class SkeletonNode(Node):
    def __init__(self):
        super().__init__('skeleton_node')

        # RGB
        self.create_subscription(
            Image,
            '/camera/color/image_raw',
            self.image_callback,
            10
        )

        # 深度
        self.create_subscription(
            Image,
            '/camera/depth/image_raw',
            self.depth_callback,
            10
        )

        self.publisher = self.create_publisher(String, '/detected_action', 10)

        self.bridge = CvBridge()
        self.depth_frame = None

        self.mp_pose = mp.solutions.pose
        self.pose = self.mp_pose.Pose()

        # ===== 状态机 =====
        self.state = "IDLE"
        self.last_action = None

        # ===== 轨迹 =====
        self.r_history = deque(maxlen=20)
        self.depth_history = deque(maxlen=10)

        self.get_logger().info("FSM + Depth node started.")

    # ================== 深度回调 ==================
    def depth_callback(self, msg):
        try:
            self.depth_frame = self.bridge.imgmsg_to_cv2(msg, desired_encoding='passthrough')
        except:
            self.depth_frame = None

    # ================== 挥手检测 ==================
    def is_waving(self):
        if len(self.r_history) < 15:
            return False

        changes = 0
        for i in range(2, len(self.r_history)):
            if (self.r_history[i] - self.r_history[i-1]) * (self.r_history[i-1] - self.r_history[i-2]) < 0:
                changes += 1

        return changes >= 3

    # ================== 握手检测（深度核心） ==================
    def is_handshake(self, wrist, frame_shape):
        if self.depth_frame is None:
            return False

        h, w = frame_shape[:2]
        px = int(wrist.x * w)
        py = int(wrist.y * h)

        if px < 0 or py < 0 or px >= w or py >= h:
            return False

        depth = self.depth_frame[py, px]

        # 去除无效深度
        if depth == 0:
            return False

        self.depth_history.append(depth)

        # 判断是否“向前伸”（深度明显变小）
        if len(self.depth_history) == 10:
            dz = self.depth_history[0] - self.depth_history[-1]

            # 阈值（根据相机调整，单位一般是毫米）
            if dz > 100:   # 手向前伸10cm
                # 同时在身体中间
                if abs(wrist.x - 0.5) < 0.2:
                    return True

        return False

    # ================== 状态机 ==================
    def update_state(self, r_wrist, r_shoulder, frame):
        self.r_history.append(r_wrist.x)

        hand_up = r_wrist.y < r_shoulder.y
        waving = self.is_waving()
        handshake = self.is_handshake(r_wrist, frame.shape)

        if self.state == "IDLE":
            if hand_up:
                self.state = "HAND_UP"

        elif self.state == "HAND_UP":
            if waving:
                self.state = "WAVING"
                return "Right Hand Wave"

            if handshake:
                self.state = "HANDSHAKE"
                return "Handshake"

            if not hand_up:
                self.state = "IDLE"

        elif self.state == "WAVING":
            if not hand_up:
                self.state = "IDLE"

        elif self.state == "HANDSHAKE":
            if not hand_up:
                self.state = "IDLE"

        return None

    # ================== 主回调 ==================
    def image_callback(self, msg):
        frame = self.bridge.imgmsg_to_cv2(msg, 'bgr8')

        results = self.pose.process(frame)

        if results.pose_landmarks:
            mp.solutions.drawing_utils.draw_landmarks(
                frame,
                results.pose_landmarks,
                mp.solutions.pose.POSE_CONNECTIONS
            )

            landmarks = results.pose_landmarks.landmark

            r_wrist = landmarks[self.mp_pose.PoseLandmark.RIGHT_WRIST.value]
            r_shoulder = landmarks[self.mp_pose.PoseLandmark.RIGHT_SHOULDER.value]

            action = self.update_state(r_wrist, r_shoulder, frame)

            if action and action != self.last_action:
                self.last_action = action

                msg_out = String()
                msg_out.data = action
                self.publisher.publish(msg_out)

                self.get_logger().info(f"Detected Action: {action}")

                cv2.putText(frame, action, (50, 50),
                            cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)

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
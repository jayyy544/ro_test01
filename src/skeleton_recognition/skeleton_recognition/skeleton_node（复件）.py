#!/usr/bin/env python3
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import String
import cv2
from cv_bridge import CvBridge
import mediapipe as mp
import math
from collections import deque


class SkeletonNode(Node):
    def __init__(self):
        super().__init__('skeleton_node')

        # 订阅相机
        self.subscription = self.create_subscription(
            Image,
            '/camera/color/image_raw',
            self.image_callback,
            10
        )

        # 发布动作
        self.publisher = self.create_publisher(String, '/detected_action', 10)

        self.bridge = CvBridge()
        self.mp_pose = mp.solutions.pose
        self.pose = self.mp_pose.Pose(
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )

        # 历史轨迹（用于挥手检测）
        self.r_wrist_history = deque(maxlen=10)
        self.l_wrist_history = deque(maxlen=10)

        self.get_logger().info("Skeleton node started.")

    # ================== 动作检测 ==================
    def detect_action(self, landmarks):
        action = None

        # 关键点
        r_wrist = landmarks[self.mp_pose.PoseLandmark.RIGHT_WRIST.value]
        r_elbow = landmarks[self.mp_pose.PoseLandmark.RIGHT_ELBOW.value]
        r_shoulder = landmarks[self.mp_pose.PoseLandmark.RIGHT_SHOULDER.value]

        l_wrist = landmarks[self.mp_pose.PoseLandmark.LEFT_WRIST.value]
        l_elbow = landmarks[self.mp_pose.PoseLandmark.LEFT_ELBOW.value]
        l_shoulder = landmarks[self.mp_pose.PoseLandmark.LEFT_SHOULDER.value]

        # ================== 1. 挥手检测（时间序列） ==================
        self.r_wrist_history.append(r_wrist.x)
        self.l_wrist_history.append(l_wrist.x)

        # 右手挥手
        if len(self.r_wrist_history) == 10:
            dx = max(self.r_wrist_history) - min(self.r_wrist_history)
            if dx > 0.15 and r_wrist.y < r_shoulder.y:
                return "Right Hand Wave"

        # 左手挥手
        if len(self.l_wrist_history) == 10:
            dx = max(self.l_wrist_history) - min(self.l_wrist_history)
            if dx > 0.15 and l_wrist.y < l_shoulder.y:
                return "Left Hand Wave"

        # ================== 2. 举手检测 ==================
        if r_wrist.y < r_shoulder.y:
            return "Right Hand Up"

        if l_wrist.y < l_shoulder.y:
            return "Left Hand Up"

        # ================== 3. “握手”（简单模拟） ==================
        # 手在身体中间 + 前伸（用x居中近似）
        if abs(r_wrist.x - 0.5) < 0.15 and r_wrist.y < r_elbow.y:
            return "Handshake"

        return None

    # ================== 回调函数 ==================
    def image_callback(self, msg):
        frame = self.bridge.imgmsg_to_cv2(msg, 'bgr8')

        try:
            results = self.pose.process(frame)
        except Exception as e:
            self.get_logger().warn(f"Mediapipe error: {e}")
            return

        action = None

        if results.pose_landmarks:
            mp.solutions.drawing_utils.draw_landmarks(
                frame,
                results.pose_landmarks,
                mp.solutions.pose.POSE_CONNECTIONS
            )

            landmarks = results.pose_landmarks.landmark
            action = self.detect_action(landmarks)

            if action:
                # 发布ROS消息
                msg_out = String()
                msg_out.data = action
                self.publisher.publish(msg_out)

                # 打印日志
                self.get_logger().info(f"Detected Action: {action}")

                # 显示在画面上
                cv2.putText(
                    frame,
                    action,
                    (50, 50),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    1,
                    (0, 255, 0),
                    2
                )

        cv2.imshow('Skeleton', frame)
        if cv2.waitKey(1) & 0xFF == 27:
            rclpy.shutdown()


# ================== 主函数 ==================
def main(args=None):
    rclpy.init(args=args)
    node = SkeletonNode()
    rclpy.spin(node)
    node.destroy_node()
    cv2.destroyAllWindows()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
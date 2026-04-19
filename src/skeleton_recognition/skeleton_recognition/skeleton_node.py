#!/usr/bin/env python3
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import String
import cv2
from cv_bridge import CvBridge
from collections import deque
import time

import mediapipe as mp

# ===== MediaPipe 0.10 Tasks API =====
from mediapipe.tasks.python import vision
from mediapipe.tasks.python.vision import PoseLandmarker, PoseLandmarkerOptions
from mediapipe.tasks.python import BaseOptions


ACTION_NONE = 'NONE'
ACTION_WAVE = 'WAVE'
ACTION_RAISE_HAND = 'RAISE_HAND'
ACTION_HANDSHAKE = 'HANDSHAKE'


class SkeletonNode(Node):
    def __init__(self):
        super().__init__('skeleton_node')

        # ===== 参数 =====
        self.declare_parameter('depth_threshold', 50.0)
        self.declare_parameter('wave_changes', 3)
        self.declare_parameter('publish_cooldown', 1.0)
        self.depth_threshold = self.get_parameter('depth_threshold').value
        self.wave_changes = self.get_parameter('wave_changes').value
        self.publish_cooldown = float(self.get_parameter('publish_cooldown').value)

        # ===== ROS =====
        self.create_subscription(Image, '/image_raw', self.image_callback, 10)
        self.publisher = self.create_publisher(String, '/detected_action', 10)
        self.bridge = CvBridge()
        self.depth_frame = None

        # ===== MediaPipe PoseLandmarker =====
        options = PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path='pose_landmarker_full.task'),
            running_mode=vision.RunningMode.IMAGE
        )
        self.pose = PoseLandmarker.create_from_options(options)

        # ===== 状态 =====
        self.state = 'IDLE'
        self.state_start_time = time.time()
        self.r_hand_up_count = 0
        self.l_hand_up_count = 0
        self.wave_count = 0
        self.l_wave_count = 0
        self.handshake_count = 0
        self.r_history = deque(maxlen=20)
        self.l_history = deque(maxlen=20)
        self.depth_history = deque(maxlen=10)
        self.last_published_action = ACTION_NONE
        self.last_publish_time = 0.0

        self.get_logger().info('Skeleton Node started with normalized /detected_action labels.')

    # ================== 深度回调 ==================
    def depth_callback(self, msg):
        try:
            self.depth_frame = self.bridge.imgmsg_to_cv2(msg, 'passthrough')
        except Exception:
            self.depth_frame = None

    # ================== 挥手检测 ==================
    def is_waving(self, history):
        if len(history) < 15:
            return False
        changes = sum(
            (history[i] - history[i-1]) * (history[i-1] - history[i-2]) < 0
            for i in range(2, len(history))
        )
        return changes >= self.wave_changes

    # ================== 握手检测 ==================
    def is_handshake(self, wrist, frame_shape):
        if self.depth_frame is None:
            return False
        h, w = frame_shape[:2]
        px = int(wrist.x * w)
        py = int(wrist.y * h)
        if px < 2 or py < 2 or px >= w-2 or py >= h-2:
            return False
        region = self.depth_frame[py-2:py+3, px-2:px+3]
        valid = region[region > 0]
        if len(valid) == 0:
            return False
        depth = float(valid.mean())
        self.depth_history.append(depth)
        if len(self.depth_history) == 10:
            dz = self.depth_history[0] - self.depth_history[-1]
            if dz > self.depth_threshold and abs(wrist.x - 0.5) < 0.2:
                return True
        return False

    # ================== 状态机 ==================
    def set_state(self, new_state):
        self.state = new_state
        self.state_start_time = time.time()

    def publish_action(self, action: str):
        now = time.time()
        if action == ACTION_NONE:
            return

        if (
            action == self.last_published_action and
            now - self.last_publish_time < self.publish_cooldown
        ):
            return

        msg_out = String()
        msg_out.data = action
        self.publisher.publish(msg_out)
        self.last_published_action = action
        self.last_publish_time = now
        self.get_logger().info(f'Detected Action: {action}')

    def update_state(self, r_wrist, r_shoulder, l_wrist, l_shoulder, frame):
        self.r_history.append(r_wrist.x)
        self.l_history.append(l_wrist.x)

        self.r_hand_up_count = self.r_hand_up_count + 1 if r_wrist.y < r_shoulder.y else 0
        self.l_hand_up_count = self.l_hand_up_count + 1 if l_wrist.y < l_shoulder.y else 0
        r_hand_up = self.r_hand_up_count > 3
        l_hand_up = self.l_hand_up_count > 3

        r_wave = self.is_waving(self.r_history) and r_hand_up
        l_wave = self.is_waving(self.l_history) and l_hand_up
        handshake = False

        self.wave_count = self.wave_count + 1 if r_wave else 0
        self.l_wave_count = self.l_wave_count + 1 if l_wave else 0
        self.handshake_count = self.handshake_count + 2 if handshake else 0

        # ===== 状态机逻辑 =====
        if self.state == 'IDLE':
            if r_hand_up or l_hand_up:
                self.set_state('HAND_UP')
                return ACTION_RAISE_HAND
        elif self.state == 'HAND_UP':
            if self.handshake_count > 2:
                self.set_state('HANDSHAKE')
                return ACTION_HANDSHAKE
            if self.wave_count > 2:
                self.set_state('WAVING')
                return ACTION_WAVE
            if self.l_wave_count > 2:
                self.set_state('WAVING')
                return ACTION_WAVE
            if not (r_hand_up or l_hand_up):
                self.set_state('IDLE')
        elif self.state == 'WAVING':
            if not (r_hand_up or l_hand_up):
                self.set_state('IDLE')
        elif self.state == 'HANDSHAKE':
            if not r_hand_up:
                self.set_state('IDLE')
        return None

    # ================== 图像回调 ==================
    def image_callback(self, msg):
        encoding = msg.encoding
        frame = self.bridge.imgmsg_to_cv2(msg, 'bgr8')

        if encoding == 'rgb8':
            frame = self.bridge.imgmsg_to_cv2(msg, desired_encoding='rgb8')
            frame_rgb = frame
        elif encoding == 'bgr8':
            frame = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        elif encoding == 'yuv422' or encoding == 'yuv422_yuy2':
            frame = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        else:
            self.get_logger().warn(f'Unsupported encoding {encoding}, trying bgr8')
            frame = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        try:
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)
            results = self.pose.detect(mp_image)
        except Exception as e:
            self.get_logger().error(f'Pose error: {e}')
            return

        if not results.pose_landmarks:
            self.set_state('IDLE')
            self.r_history.clear()
            self.l_history.clear()
            self.depth_history.clear()
            return

        landmarks = results.pose_landmarks[0]
        from mediapipe.framework.formats import landmark_pb2

        landmark_list = landmark_pb2.NormalizedLandmarkList()
        for lm in landmarks:
            landmark_list.landmark.add(
                x=lm.x,
                y=lm.y,
                z=lm.z,
                visibility=lm.visibility
            )

        mp.solutions.drawing_utils.draw_landmarks(
            frame,
            landmark_list,
            mp.solutions.pose.POSE_CONNECTIONS
        )

        r_wrist = landmarks[16]
        r_shoulder = landmarks[12]
        l_wrist = landmarks[15]
        l_shoulder = landmarks[11]

        action = self.update_state(r_wrist, r_shoulder, l_wrist, l_shoulder, frame)
        if action:
            cv2.putText(frame, action, (50, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            self.publish_action(action)

        cv2.putText(frame, f"State: {self.state}", (50, 100), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 0), 2)
        cv2.imshow('Skeleton', frame)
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

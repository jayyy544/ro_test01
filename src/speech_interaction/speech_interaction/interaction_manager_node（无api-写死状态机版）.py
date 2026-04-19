import time

import rclpy
from rclpy.node import Node
from std_msgs.msg import String


class InteractionManagerNode(Node):
    def __init__(self):
        super().__init__('interaction_manager_node')

        self.sub = self.create_subscription(
            String,
            '/detected_action',
            self.action_callback,
            10
        )
        self.speech_sub = self.create_subscription(
            String,
            '/speech_text',
            self.speech_callback,
            10
        )

        self.normalized_pub = self.create_publisher(String, '/normalized_action', 10)
        self.reply_pub = self.create_publisher(String, '/robot_reply', 10)
        self.command_pub = self.create_publisher(String, '/robot_command', 10)

        self.last_action = ''
        self.last_time = 0.0
        self.debounce_sec = 2.0
        
        self.action_context = 'UNKNOWN'
        self.action_context_time = 0.0
        self.action_context_timeout = 5.0

        self.get_logger().info('interaction_manager_node started')

    def normalize_action(self, raw_action: str) -> str:
        raw_action = raw_action.strip()

        if raw_action in ['Left Hand Wave', 'Right Hand Wave', 'Waving']:
            return 'WAVE'

        return 'UNKNOWN'

    def action_callback(self, msg: String):
        raw_action = msg.data
        action = self.normalize_action(raw_action)
        now = time.time()

        if action == 'UNKNOWN':
            return

        if action == self.last_action and (now - self.last_time) < self.debounce_sec:
            return

        self.last_action = action
        self.last_time = now
        
        self.action_context = action
        self.action_context_time = now

        normalized_msg = String()
        normalized_msg.data = action
        self.normalized_pub.publish(normalized_msg)

        self.get_logger().info(f'raw: {raw_action} -> normalized: {action}')

        # 先写死规则，不用 LLM
        if action == 'WAVE':
            reply_msg = String()
            reply_msg.data = '你好，我看到你在挥手。'
            self.reply_pub.publish(reply_msg)

            command_msg = String()
            command_msg.data = 'WAVE_BACK'
            self.command_pub.publish(command_msg)

            self.get_logger().info('Published /robot_reply and /robot_command')
            
        
        
    def speech_callback(self, msg: String):
        speech_text = msg.data.strip()
        now = time.time()

        if not speech_text:
            return

        reply_msg = String()
        command_msg = String()

        recent_action = 'NONE'
        if (now - self.action_context_time) < self.action_context_timeout:
            recent_action = self.action_context

        if '你好' in speech_text:
            if recent_action == 'WAVE':
                reply_msg.data = '你好，我看到你在挥手，很高兴和你交流。'
                command_msg.data = 'WAVE_BACK'
            else:
                reply_msg.data = '你好，很高兴和你交流。'
                command_msg.data = 'WAVE_BACK'

        elif '你是谁' in speech_text:
            if recent_action == 'WAVE':
                reply_msg.data = '我是一个视听交互机器人，我也看到了你的挥手。'
                command_msg.data = 'WAVE_BACK'
            else:
                reply_msg.data = '我是一个视听交互机器人。'
                command_msg.data = 'WAVE_BACK'

        else:
            if recent_action == 'WAVE':
                reply_msg.data = f'我收到了你的话：{speech_text}，也看到了你在挥手。'
                command_msg.data = 'WAVE_BACK'
            else:
                reply_msg.data = f'我收到了你的话：{speech_text}'
                command_msg.data = 'NONE'

        self.reply_pub.publish(reply_msg)
        self.command_pub.publish(command_msg)

        self.get_logger().info(f'speech_text: {speech_text}')
        self.get_logger().info(f'recent_action: {recent_action}')
        self.get_logger().info(f'published command: {command_msg.data}')


def main(args=None):
    rclpy.init(args=args)
    node = InteractionManagerNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()

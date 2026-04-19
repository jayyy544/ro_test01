#!/usr/bin/env python3
import json
import time
import uuid

import rclpy
from rclpy.node import Node
from std_msgs.msg import String


class InteractionManagerNode(Node):
    def __init__(self):
        super().__init__('interaction_manager_node')

        # ===== 参数 =====
        self.declare_parameter('request_cooldown', 2.0)
        self.declare_parameter('dialogue_timeout', 4.0)
        self.declare_parameter('recent_action_timeout', 3.0)
        self.declare_parameter(
            'allowed_actions',
            ['NONE', 'WAVE_BACK', 'OPEN_ARMS', 'POINT_FRONT']
        )

        self.request_cooldown = float(self.get_parameter('request_cooldown').value)
        self.dialogue_timeout = float(self.get_parameter('dialogue_timeout').value)
        self.recent_action_timeout = float(self.get_parameter('recent_action_timeout').value)
        self.allowed_actions = list(self.get_parameter('allowed_actions').value)
        
        
        # ===== 状态 =====
        self.current_state = 'IDLE'
        self.recent_action = 'NONE'
        self.last_request_time = 0.0
        #self.request_cooldown = 2.0  # 防止动作连续触发刷屏
        
        self.pending_request_id = None
        self.pending_start_time = 0.0
        #self.dialogue_timeout = 4.0
        self.last_action_time = 0.0
        
        self.last_speech_text = ''
        self.last_robot_reply = ''
        self.last_robot_command = 'NONE'

        # ===== 订阅 =====
        self.create_subscription(String, '/speech_text', self.speech_callback, 10)
        self.create_subscription(String, '/detected_action', self.action_callback, 10)
        self.create_subscription(String, '/dialogue_response', self.dialogue_response_callback, 10)

        # ===== 发布 =====
        self.dialogue_request_pub = self.create_publisher(String, '/dialogue_request', 10)
        self.robot_reply_pub = self.create_publisher(String, '/robot_reply', 10)
        self.robot_command_pub = self.create_publisher(String, '/robot_command', 10)
        self.status_pub = self.create_publisher(String, '/interaction_status', 10)
        
        self.create_timer(0.5, self.check_dialogue_timeout)

        #self.get_logger().info('interaction_manager_node started.')
        self.get_logger().info(
            f'interaction_manager_node started. '
            f'request_cooldown={self.request_cooldown}, '
            f'dialogue_timeout={self.dialogue_timeout}, '
            f'allowed_actions={self.allowed_actions}'
        )

    def normalize_action(self, raw_action: str) -> str:
        text = raw_action.strip()

        mapping = {
            '挥手': 'WAVE',
            'wave': 'WAVE',
            'WAVE': 'WAVE',
            'hello': 'WAVE',
            '举手': 'RAISE_HAND',
            'raise_hand': 'RAISE_HAND',
            'RAISE_HAND': 'RAISE_HAND',
            'none': 'NONE',
            'NONE': 'NONE',
            'unknown': 'NONE',
            'UNKNOWN': 'NONE',
        }

        return mapping.get(text, text.upper() if text else 'NONE')

    def action_callback(self, msg: String):
        raw_action = msg.data.strip()
        self.recent_action = self.normalize_action(raw_action)
        self.last_action_time = time.time()

        self.get_logger().info(
            f'Received /detected_action: raw={raw_action}, normalized={self.recent_action}'
        )
        
        self.publish_status()

        # 这里只保留一个最简单的动作触发：挥手
        if self.recent_action == 'WAVE':
            self.send_dialogue_request(speech_text='', trigger='action')

    def speech_callback(self, msg: String):
        speech_text = msg.data.strip()
        if not speech_text:
            return

        self.last_speech_text = speech_text
        
        self.get_logger().info(f'Received /speech_text: {speech_text}')
        self.publish_status()
        self.send_dialogue_request(speech_text=speech_text, trigger='speech')
        
    def get_effective_recent_action(self) -> str:
        if self.recent_action == 'NONE':
            return 'NONE'

        now = time.time()
        if now - self.last_action_time > self.recent_action_timeout:
            return 'NONE'

        return self.recent_action

        
    def send_dialogue_request(self, speech_text: str, trigger: str):
        now = time.time()

        if trigger == 'action' and (now - self.last_request_time < self.request_cooldown):
            return

        request_id = str(uuid.uuid4())
        effective_action = self.get_effective_recent_action()

        self.current_state = 'THINKING'
        self.pending_request_id = request_id
        self.pending_start_time = now

        request_data = {
            'request_id': request_id,
            'speech_text': speech_text,
            #'recent_action': self.recent_action,
            'recent_action': effective_action,
            'current_state': self.current_state,
            #'allowed_actions': ['NONE', 'WAVE_BACK', 'OPEN_ARMS', 'POINT_FRONT'],
            'allowed_actions': self.allowed_actions,
            'trigger': trigger,
            'timestamp': now
        }

        msg = String()
        msg.data = json.dumps(request_data, ensure_ascii=False)
        self.dialogue_request_pub.publish(msg)

        self.last_request_time = now
        self.get_logger().info(f'Published /dialogue_request: {msg.data}')
        self.publish_status()

    def dialogue_response_callback(self, msg: String):
        self.get_logger().info(f'Received /dialogue_response: {msg.data}')

        try:
            data = json.loads(msg.data)
        except Exception as e:
            self.get_logger().error(f'Failed to parse dialogue_response JSON: {e}')
            return

        response_request_id = data.get('request_id', '')
        status = data.get('status', 'ok')

        if self.pending_request_id is None:
            self.get_logger().warn('No pending request, ignore this response.')
            return

        if response_request_id != self.pending_request_id:
            self.get_logger().warn(
                f'Unmatched request_id: got {response_request_id}, expected {self.pending_request_id}'
            )
            return

        self.pending_request_id = None
        self.pending_start_time = 0.0

        if status != 'ok':
            self.last_robot_reply = '我暂时没能正确理解你的意思，请再说一遍。'
            self.last_robot_command = 'NONE'

            fallback_msg = String()
            fallback_msg.data = self.last_robot_reply
            self.robot_reply_pub.publish(fallback_msg)

            self.current_state = 'IDLE'
            self.publish_status()
            return
        
        reply_text = data.get('reply_text', '')
        robot_action = data.get('robot_action', 'NONE')
        need_action = data.get('need_action', False)

        if reply_text:
            self.current_state = 'SPEAKING'
            self.last_robot_reply = reply_text
            
            reply_msg = String()
            reply_msg.data = reply_text
            self.robot_reply_pub.publish(reply_msg)
            self.get_logger().info(f'Published /robot_reply: {reply_text}')

        if need_action and robot_action != 'NONE':
            self.current_state = 'ACTING'
            self.last_robot_command = robot_action
            
            cmd_msg = String()
            cmd_msg.data = robot_action
            self.robot_command_pub.publish(cmd_msg)
            self.get_logger().info(f'Published /robot_command: {robot_action}')
        else:
            self.last_robot_command = 'NONE'    
            
        self.current_state = 'IDLE'
        self.publish_status()
        
    def dialogue_response_callback(self, msg: String):
        self.get_logger().info(f'Received /dialogue_response: {msg.data}')

        try:
            data = json.loads(msg.data)
        except Exception as e:
            self.get_logger().error(f'Failed to parse dialogue_response JSON: {e}')
            return

        response_request_id = data.get('request_id', '')
        status = data.get('status', 'ok')

        # 只接收当前正在等待的那条响应
        if self.pending_request_id is None:
            self.get_logger().warn('No pending request, ignore this response.')
            return

        if response_request_id != self.pending_request_id:
            self.get_logger().warn(
                f'Unmatched request_id: got {response_request_id}, expected {self.pending_request_id}'
            )
            return

        # 收到匹配响应，清空等待状态
        self.pending_request_id = None
        self.pending_start_time = 0.0

        if status != 'ok':
            fallback_msg = String()
            fallback_msg.data = '我暂时没能正确理解你的意思，请再说一遍。'
            self.robot_reply_pub.publish(fallback_msg)
            self.current_state = 'IDLE'
            return

        reply_text = data.get('reply_text', '')
        robot_action = data.get('robot_action', 'NONE')
        need_action = data.get('need_action', False)

        if reply_text:
            self.current_state = 'SPEAKING'
            reply_msg = String()
            reply_msg.data = reply_text
            self.robot_reply_pub.publish(reply_msg)
            self.get_logger().info(f'Published /robot_reply: {reply_text}')

        if need_action and robot_action != 'NONE':
            self.current_state = 'ACTING'
            cmd_msg = String()
            cmd_msg.data = robot_action
            self.robot_command_pub.publish(cmd_msg)
            self.get_logger().info(f'Published /robot_command: {robot_action}')

        self.current_state = 'IDLE'
        
    def check_dialogue_timeout(self):
        if self.pending_request_id is None:
            return

        now = time.time()
        if now - self.pending_start_time > self.dialogue_timeout:
            self.get_logger().warn(
                f'Dialogue timeout for request_id={self.pending_request_id}'
            )
            
            self.last_robot_reply = '我正在处理中，请再说一遍。'
            self.last_robot_command = 'NONE'

            timeout_reply = String()
            timeout_reply.data = self.last_robot_reply
            self.robot_reply_pub.publish(timeout_reply)

            self.pending_request_id = None
            self.pending_start_time = 0.0
            self.current_state = 'IDLE'
            self.publish_status()
            
    def get_effective_recent_action(self) -> str:
        if self.recent_action == 'NONE':
            return 'NONE'
    
        now = time.time()
        if now - self.last_action_time > self.recent_action_timeout:
            return 'NONE'

        return self.recent_action
        
    def publish_status(self):
        status_data = {
            'current_state': self.current_state,
            'recent_action': self.get_effective_recent_action(),
            'speech_text': self.last_speech_text,
            'robot_reply': self.last_robot_reply,
            'robot_command': self.last_robot_command,
            'pending_request_id': self.pending_request_id or '',
            'is_waiting_response': self.pending_request_id is not None
        }

        msg = String()
        msg.data = json.dumps(status_data, ensure_ascii=False)
        self.status_pub.publish(msg)

        self.get_logger().info(f'Published /interaction_status: {msg.data}')


def main(args=None):
    rclpy.init(args=args)
    node = InteractionManagerNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()

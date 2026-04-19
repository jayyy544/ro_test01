#!/usr/bin/env python3
import json

import rclpy
from rclpy.node import Node
from std_msgs.msg import String

from speech_interaction.dialogue_rule_engine import generate_dialogue_response
from speech_interaction.dialogue_api_adapter import generate_api_stub_response


class FakeDialogueNode(Node):
    def __init__(self):
        super().__init__('fake_dialogue_node')

        self.declare_parameter('backend', 'rule')
        self.backend = self.get_parameter('backend').value

        self.create_subscription(String, '/dialogue_request', self.request_callback, 10)
        self.response_pub = self.create_publisher(String, '/dialogue_response', 10)

        self.get_logger().info(f'fake_dialogue_node started. backend={self.backend}')

        
    def request_callback(self, msg: String):
        self.get_logger().info(f'Received /dialogue_request: {msg.data}')

        try:
            req = json.loads(msg.data)
        except Exception as e:
            self.get_logger().error(f'Failed to parse dialogue_request JSON: {e}')
            return

        request_id = req.get('request_id', '')
        speech_text = req.get('speech_text', '').strip()
        recent_action = req.get('recent_action', 'NONE')

        if self.backend == 'rule':
            result = generate_dialogue_response(
                request_id=request_id,
                speech_text=speech_text,
                recent_action=recent_action
            )
        elif self.backend == 'api_stub':
            result = generate_api_stub_response(
                request_id=request_id,
                speech_text=speech_text,
                recent_action=recent_action
            )
        else:
            result = {
                'request_id': request_id,
                'status': 'error',
                'intent': 'backend_error',
                'reply_text': f'未知 backend: {self.backend}',
                'robot_action': 'NONE',
                'need_action': False,
                'source': self.backend
            }

        # ===== 保证每条响应都有 source =====
        if 'source' not in result:
            result['source'] = self.backend

        out = String()
        out.data = json.dumps(result, ensure_ascii=False)
        self.response_pub.publish(out)

        self.get_logger().info(f'Published /dialogue_response: {out.data}')


def main(args=None):
    rclpy.init(args=args)
    node = FakeDialogueNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()

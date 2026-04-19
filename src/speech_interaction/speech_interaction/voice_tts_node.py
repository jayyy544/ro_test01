#!/usr/bin/env python3

import queue
import threading
import subprocess

import rclpy
from rclpy.node import Node
from std_msgs.msg import String


class VoiceTTSNode(Node):
    def __init__(self):
        super().__init__('voice_tts_node')

        self.subscription = self.create_subscription(
            String,
            '/robot_reply',
            self.reply_callback,
            10
        )

        self.tts_queue = queue.Queue()
        self.worker = threading.Thread(target=self.tts_worker, daemon=True)
        self.worker.start()

        self.get_logger().info('Voice TTS node started.')

    def reply_callback(self, msg: String):
        text = msg.data.strip()
        if text:
            self.get_logger().info(f'Speaking text: {text}')
            self.tts_queue.put(text)

    def tts_worker(self):
        while True:
            text = self.tts_queue.get()
            if text is None:
                break
            try:
                subprocess.run(
                    ['espeak-ng', '-v', 'cmn', '-s', '140', text],
                    check=False
                )
            except Exception as e:
                self.get_logger().error(f'TTS error: {e}')

    def destroy_node(self):
        try:
            self.tts_queue.put(None)
        except Exception:
            pass
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = VoiceTTSNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()

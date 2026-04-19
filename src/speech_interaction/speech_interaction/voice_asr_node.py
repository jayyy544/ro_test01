#!/usr/bin/env python3
import json
import os
import queue

import rclpy
from rclpy.node import Node
from std_msgs.msg import String

import sounddevice as sd
from vosk import Model, KaldiRecognizer


class VoiceASRNode(Node):
    def __init__(self):
        super().__init__('voice_asr_node')

        self.declare_parameter(
            'model_path',
            os.path.expanduser('~/robot/models/vosk-model-small-cn-0.22')
        )
        self.declare_parameter('samplerate', 16000)
        self.declare_parameter('device', -1)

        model_path = self.get_parameter('model_path').value
        self.samplerate = int(self.get_parameter('samplerate').value)
        self.device = int(self.get_parameter('device').value)

        self.publisher_ = self.create_publisher(String, '/speech_text', 10)
        self.audio_queue = queue.Queue()

        if not os.path.exists(model_path):
            self.get_logger().error(f'Vosk model not found: {model_path}')
            raise FileNotFoundError(model_path)

        self.model = Model(model_path)
        self.recognizer = KaldiRecognizer(self.model, self.samplerate)

        self.stream = sd.RawInputStream(
            samplerate=self.samplerate,
            blocksize=8000,
            device=None if self.device < 0 else self.device,
            dtype='int16',
            channels=1,
            callback=self.audio_callback
        )
        self.stream.start()

        self.timer = self.create_timer(0.05, self.process_audio)
        self.get_logger().info('Voice ASR node started.')

    def audio_callback(self, indata, frames, time_info, status):
        if status:
            self.get_logger().warn(f'Audio status: {status}')
        self.audio_queue.put(bytes(indata))

    def process_audio(self):
        while not self.audio_queue.empty():
            data = self.audio_queue.get()

            if self.recognizer.AcceptWaveform(data):
                result = json.loads(self.recognizer.Result())
                text = result.get('text', '').strip()

                if text:
                    msg = String()
                    msg.data = text
                    self.publisher_.publish(msg)
                    self.get_logger().info(f'ASR: {text}')

    def destroy_node(self):
        try:
            self.stream.stop()
            self.stream.close()
        except Exception:
            pass
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = VoiceASRNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
import json
import tkinter as tk

import rclpy
from rclpy.node import Node
from std_msgs.msg import String


class StatusPanelNode(Node):
    def __init__(self):
        super().__init__('status_panel_node')

        self.latest_status = {
            'current_state': 'IDLE',
            'recent_action': 'NONE',
            'speech_text': '',
            'robot_reply': '',
            'robot_command': 'NONE',
            'intent': '',
            'source': '',
            'pending_request_id': '',
            'is_waiting_response': False,
        }

        self.create_subscription(
            String,
            '/interaction_status',
            self.status_callback,
            10
        )

        self.get_logger().info('status_panel_node started.')

    def status_callback(self, msg: String):
        try:
            data = json.loads(msg.data)
            self.latest_status.update(data)
        except Exception as e:
            self.get_logger().error(f'Failed to parse /interaction_status: {e}')


class StatusPanelApp:
    def __init__(self, node: StatusPanelNode):
        self.node = node
        self.root = tk.Tk()
        self.root.title('Speech Interaction Status Panel')
        self.root.geometry('860x620')
        self.root.minsize(860, 620)

        self.current_state_var = tk.StringVar(value='IDLE')
        self.recent_action_var = tk.StringVar(value='NONE')
        self.robot_command_var = tk.StringVar(value='NONE')
        self.intent_var = tk.StringVar(value='')
        self.source_var = tk.StringVar(value='')
        self.request_id_var = tk.StringVar(value='')
        self.waiting_var = tk.StringVar(value='False')

        self._build_ui()
        self.root.protocol('WM_DELETE_WINDOW', self.on_close)
        
        
    def _build_ui(self):
        title = tk.Label(
            self.root,
            text='Speech Interaction Debug Panel',
            font=('Arial', 16, 'bold')
        )
        title.pack(pady=10)

        top_frame = tk.Frame(self.root)
        top_frame.pack(fill='x', padx=12, pady=8, anchor='n')

        self._add_row(top_frame, 'Current State:', self.current_state_var, 0)
        self._add_row(top_frame, 'Recent Action:', self.recent_action_var, 1)
        self._add_row(top_frame, 'Robot Command:', self.robot_command_var, 2)
        self._add_row(top_frame, 'Intent:', self.intent_var, 3)
        self._add_row(top_frame, 'Source:', self.source_var, 4)
        self._add_row(top_frame, 'Pending Request ID:', self.request_id_var, 5)
        self._add_row(top_frame, 'Waiting Response:', self.waiting_var, 6)

        speech_frame = tk.LabelFrame(self.root, text='Speech Text', padx=8, pady=8)
        speech_frame.pack(fill='both', expand=False, padx=12, pady=6)

        self.speech_text_widget = tk.Text(
            speech_frame,
            height=5,
            wrap='word',
            font=('Arial', 12)
        )
        self.speech_text_widget.pack(fill='both', expand=True)

        reply_frame = tk.LabelFrame(self.root, text='Robot Reply', padx=8, pady=8)
        reply_frame.pack(fill='both', expand=True, padx=12, pady=6)

        self.robot_reply_widget = tk.Text(
            reply_frame,
            height=10,
            wrap='word',
            font=('Arial', 12)
        )
        self.robot_reply_widget.pack(fill='both', expand=True)

    def _add_row(self, parent, label_text, var, row):
        label = tk.Label(parent, text=label_text, width=18, anchor='w', font=('Arial', 11, 'bold'))
        label.grid(row=row, column=0, sticky='w', padx=4, pady=4)

        value = tk.Label(parent, textvariable=var, anchor='w', font=('Arial', 11))
        value.grid(row=row, column=1, sticky='w', padx=4, pady=4)

        
    def update_ui(self):
        status = self.node.latest_status

        self.current_state_var.set(str(status.get('current_state', '')))
        self.recent_action_var.set(str(status.get('recent_action', '')))
        self.robot_command_var.set(str(status.get('robot_command', '')))
        self.intent_var.set(str(status.get('intent', '')))
        self.source_var.set(str(status.get('source', '')))
        self.waiting_var.set(str(status.get('is_waiting_response', False)))

        self._set_text(self.speech_text_widget, str(status.get('speech_text', '')))
        self._set_text(self.robot_reply_widget, str(status.get('robot_reply', '')))
        
    def update_ui(self):
        status = self.node.latest_status

        self.current_state_var.set(str(status.get('current_state', '')))
        self.recent_action_var.set(str(status.get('recent_action', '')))
        self.robot_command_var.set(str(status.get('robot_command', '')))
        self.intent_var.set(str(status.get('intent', '')))
        self.source_var.set(str(status.get('source', '')))
        self.request_id_var.set(str(status.get('pending_request_id', '')))
        self.waiting_var.set(str(status.get('is_waiting_response', False)))

        self._set_text(self.speech_text_widget, str(status.get('speech_text', '')))
        self._set_text(self.robot_reply_widget, str(status.get('robot_reply', '')))

    def _set_text(self, widget, text):
        widget.config(state='normal')
        widget.delete('1.0', tk.END)
        widget.insert(tk.END, text)
        widget.see(tk.END)
        widget.config(state='disabled')

    def poll_ros(self):
        try:
            rclpy.spin_once(self.node, timeout_sec=0.0)
            self.update_ui()
        except Exception as e:
            self.node.get_logger().error(f'poll_ros error: {e}')

        self.root.after(100, self.poll_ros)

    def on_close(self):
        self.root.destroy()

    def run(self):
        self.poll_ros()
        self.root.mainloop()


def main(args=None):
    rclpy.init(args=args)
    node = StatusPanelNode()
    app = StatusPanelApp(node)

    try:
        app.run()
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()

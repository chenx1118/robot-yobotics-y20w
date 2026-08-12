livox_setup: {type: string, default: /home/nvidia/BPP/livox_ws/install/setup.bash}
lio_setup: {type: string, default: /home/nvidia/BPP/superlioT/install/setup.bash}
nav_setup: {type: string, default: /home/nvidia/BPP/nav/install_ros2/setup.bash}
start_livox: {type: bool, default: true}
start_lio: {type: bool, default: true}
start_navigation: {type: bool, default: true}
lio_mode: {type: string, default: relocation, choices: [relocation, mapping]}
start_rviz: {type: bool, default: true}
goals_path: {type: string, default: /home/nvidia/BPP/nav/src/cpp_nav/config/goals.yaml}

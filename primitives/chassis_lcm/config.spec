cat > config.spec <<'EOF'
lcm_url:
  type: string
  default: "udpm://239.255.76.67:7667?ttl=1&interface=enP8p1s0"

lcm_channel:
  type: string
  default: "NAV_CONTROL"

send_rate_hz:
  type: float
  default: 20.0

max_linear_speed:
  type: float
  default: 0.9

max_lateral_speed:
  type: float
  default: 0.3

max_angular_speed:
  type: float
  default: 0.05

default_duration_sec:
  type: float
  default: 0.5

max_duration_sec:
  type: float
  default: 2.0

walk_state:
  type: int
  default: 0

stop_state:
  type: int
  default: 0

stop_frame_count:
  type: int
  default: 1

dry_run:
  type: bool
  default: false
EOF

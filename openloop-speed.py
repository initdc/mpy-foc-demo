import machine
import math
import time

# Q1: 电机不启转 或 自行换向
# A1: 相序与电角度方向不匹配 (Most Likely)
#     交换电机三根线中的任意两根（如 U 和 V）。

# --- 硬件配置 ---
EN_PIN = 12
PHASE_PINS = [9, 10, 11]
PWM_FREQ = 20 * 1000  # FOC 建议使用 20kHz 以上以消除噪音

# --- FOC 参数 ---
VOLTAGE_LIMIT = 0.1  # 输出强度 (0.0 ~ 1.0)，建议先从低电压开始测试
TARGET_VELOCITY = 100.0 # 目标速度 (rad/s)

# --- 初始化 ---
en = machine.Pin(EN_PIN, machine.Pin.OUT, value=1)
# 初始化 PWM，默认占空比 0
pwms = [machine.PWM(machine.Pin(p), freq=PWM_FREQ) for p in PHASE_PINS]
for p in pwms: p.duty_u16(0)

def set_pwm(u, v, w):
    """将 0-1.0 的电压映射到 PWM 占空比"""
    # 限制范围防止溢出
    u = max(0, min(1, u))
    v = max(0, min(1, v))
    w = max(0, min(1, w))
    pwms[0].duty_u16(int(u * 65535))
    pwms[1].duty_u16(int(v * 65535))
    pwms[2].duty_u16(int(w * 65535))

def svpwm(v_q, v_d, angle):
    """
    简化的 SVPWM / Sine PWM 算法
    v_q: 期望扭矩电压
    v_d: 期望磁场电压 (通常为 0)
    angle: 电角度 (弧度)
    """
    # 1. 反向 Park 变换 (将旋转坐标系转回静止坐标系 alpha/beta)
    v_alpha = -v_q * math.sin(angle) + v_d * math.cos(angle)
    v_beta =  v_q * math.cos(angle) + v_d * math.sin(angle)
    
    # 2. 反向 Clarke 变换 (得到三相波形)
    u = v_alpha
    v = -0.5 * v_alpha + (math.sqrt(3)/2) * v_beta
    w = -0.5 * v_alpha - (math.sqrt(3)/2) * v_beta
    
    # 3. 注入三次谐波 (SVPWM 优化，使电压利用率提升 15%)
    # 简化处理：加上一个中心偏移，使其适合单电源驱动
    center = (max(u, v, w) + min(u, v, w)) / 2
    u = u - center + 0.5
    v = v - center + 0.5
    w = w - center + 0.5
    
    set_pwm(u, v, w)

# --- 主循环 ---
shaft_angle = 0.0
last_time = time.ticks_us()

print("FOC 开环运行中... 速度:", TARGET_VELOCITY)

try:
    while True:
        # 1. 时间计算
        now = time.ticks_us()
        dt = time.ticks_diff(now, last_time) / 1000000.0
        last_time = now
        
        # 2. 更新角度 (开环累加)
        shaft_angle += TARGET_VELOCITY * dt
        # 保持角度在 0 ~ 2*PI 之间，防止数值溢出精度下降
        shaft_angle %= (2 * math.pi)
        
        # 3. 执行 FOC 核心算法
        # 在开环模式下，我们直接假设转子角度等于 shaft_angle
        svpwm(VOLTAGE_LIMIT, 0, shaft_angle)
        
        # 适当的小延迟，给 CPU 留一点呼吸空间
        # 注意：这个延迟越小，FOC 波形越平滑
        time.sleep_us(100)

except KeyboardInterrupt:
    print("停止驱动")
    en.value(0)
    for p in pwms:
        p.duty_u16(0)
        p.deinit()
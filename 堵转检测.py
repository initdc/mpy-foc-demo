import machine
import math
import time

# --- 硬件配置 ---
EN_PIN = 12
PHASE_PINS = [9, 10, 11]
CURR_U_PIN = 26
CURR_V_PIN = 27

# --- FOC 参数 ---
PWM_FREQ = 20000
VOLTAGE_LIMIT = 0.1
TARGET_VELOCITY = 100 #转速 与需求电压正相关
STALL_I_LIMIT = 2  # 精调限流

# --- 初始化硬件 ---
en = machine.Pin(EN_PIN, machine.Pin.OUT, value=0)
pwms = [machine.PWM(machine.Pin(p), freq=PWM_FREQ) for p in PHASE_PINS]
adc_u = machine.ADC(machine.Pin(CURR_U_PIN))
adc_v = machine.ADC(machine.Pin(CURR_V_PIN))

# --- 零位校准 (Zero-Current Calibration) ---
print("正在校准电流偏移...")
offset_u = sum([adc_u.read_u16() for _ in range(100)]) / 100
offset_v = sum([adc_v.read_u16() for _ in range(100)]) / 100
print("校准完成。Offset U: {:.1f}, V: {:.1f}".format(offset_u, offset_v))

I_COEFF = 0.0010071
def get_currents():
    """计算实时电流 (A)"""
    raw_u = adc_u.read_u16()
    raw_v = adc_v.read_u16()
    
    # 将 16 位读数转换为电压差
    # 假设系统电压 3.3V，Gain=50, R=0.001
    # 电压差 = (raw - offset) / 65535 * 3.3
    # I = 电压差 / (Gain * R) = 电压差 / 0.05
    # 预先计算好的系数 (10x 工程师推荐)
    # 3.3 / (65535 * 0.05) = 0.001007095
    i_u = (raw_u - offset_u) * I_COEFF
    i_v = (raw_v - offset_v) * I_COEFF
    # print(i_u, i_v)
    return i_u, i_v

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

en.value(1)
start_time = time.ticks_ms() 
print("电机已使能，3s 启转检测屏蔽期...")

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
    
        iu, iv = get_currents()
        # 堵转/过流检测
        elapsed = time.ticks_diff(time.ticks_ms(), start_time)
        if elapsed > 3000:
            if abs(iu) > STALL_I_LIMIT or abs(iv) > STALL_I_LIMIT:
                raise Exception("过流故障! U:{:.3f}A V:{:.3f}A".format(iu, iv))
        #else:
            #print(iu, iv)
        # 适当的小延迟，给 CPU 留一点呼吸空间
        # 注意：这个延迟越小，FOC 波形越平滑
        time.sleep_us(100)

except Exception as e:
    print(e)
finally:
    en.value(0)
    for p in pwms: p.duty_u16(0)
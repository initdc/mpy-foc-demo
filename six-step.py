from machine import Pin, PWM
import time

PWM_FREQ=20 * 1000 # 20kHz
PWM_DUTY=0.1 # 10% 占空比

# 初始化使能引脚
en = Pin(12, Pin.OUT)
en.value(1) # 开启驱动器

# 初始化三相引脚
p9 = PWM(Pin(9), freq=PWM_FREQ)  # U
p10 = PWM(Pin(10), freq=PWM_FREQ) # V
p11 = PWM(Pin(11), freq=PWM_FREQ) # W

phases = [p9, p10, p11]
duty_u16_val = int(PWM_DUTY * 2**16)

def set_step(step):
    # 先全部清零（防止短路）
    for p in phases:
        p.duty_u16(0)
    
    if step == 1:   # W+ V-
        p11.duty_u16(duty_u16_val); p10.duty_u16(0)
    elif step == 2: # U+ V-
        p9.duty_u16(duty_u16_val);  p10.duty_u16(0)
    elif step == 3: # U+ W-
        p9.duty_u16(duty_u16_val);  p11.duty_u16(0)
    elif step == 4: # V+ W-
        p10.duty_u16(duty_u16_val); p11.duty_u16(0)
    elif step == 5: # V+ U-
        p10.duty_u16(duty_u16_val); p9.duty_u16(0)
    elif step == 6: # W+ U-
        p11.duty_u16(duty_u16_val); p9.duty_u16(0)

# 简单转动测试
print("电机使能开启...")
try:
    while True:
        for i in range(1, 7):
            set_step(i)
            time.sleep_ms(100) # 调节此延迟改变转速
 
except KeyboardInterrupt:
    en.value(0)
    for p in phases: p.deinit()
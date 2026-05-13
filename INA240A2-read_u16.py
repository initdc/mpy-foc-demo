import machine
import time

CURR_U_PIN = 26
CURR_V_PIN = 27

adc_u = machine.ADC(machine.Pin(CURR_U_PIN))
adc_v = machine.ADC(machine.Pin(CURR_V_PIN))

try:
    while True:
        v_u = adc_u.read_u16()
        v_v = adc_v.read_u16() 
        print(v_u, v_v)
        time.sleep_ms(100)

except KeyboardInterrupt:
    print("\n用户手动停止")

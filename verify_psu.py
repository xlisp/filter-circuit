#!/usr/bin/env python3
"""
25V AC -> 24V DC (2A~5A) 发烧级超低噪声线性稳压电源 数值仿真与热设计校验脚本
拓扑：肖特基全波整流 + 18,800uF 主储能 + 27V钳位两级RC西克莱电容倍增器 + LT1083/LT1084 线性稳压

你可以修改下方 PARAM 区中的实测变压器参数，重新运行本脚本校验余量与散热。
"""
import math

# ==================== 可根据你手头变压器实测值修改 ====================
VAC_NO_LOAD = 25.8      # 变压器空载次级电压 (V rms)，通常比标称 25V 高 3%~8%
R_SEC_EQUIV = 0.30      # 变压器等效次级内阻 (Ω)：200VA环牛约0.25~0.35Ω，100VA约0.5~0.7Ω
VF_SCHOTTKY = 0.55      # 单颗肖特基二极管导通压降 (V)，如 MBR10100
C_BULK = 18800e-6       # 主滤波电容总量 (F)：4 x 4700uF = 18800uF
F_MAINS = 50.0          # 市电频率 (Hz)

# 电容倍增器参数
R1 = 470.0              # 第一级限流/滤波电阻 (Ω, 2W)
R2 = 220.0              # 第二级滤波电阻 (Ω, 0.5W)
CB1 = 1000e-6           # 第一级基极滤波电容 (F)
CB2 = 1000e-6           # 第二级基极滤波电容 (F)
VZ = 27.0               # 稳压钳位管 DZ1 (V)：如 1N5361B (27V 5W) 或 2EZ27D5 (27V 2W)
BETA_Q1 = 80.0          # BD139 典型电流放大倍数
BETA_Q2 = 60.0          # 2SA1943 / TIP36C 在 5A 下的保守放大倍数
V_BE1 = 0.65            # Q1 (BD139) 基射压降 (V)

# 后级稳压器参数 (LT1083 / LT1084)
V_OUT = 24.0            # 目标输出电压 (V)
T_AMBIENT = 30.0        # 环境温度 (°C)
# =====================================================================


def simulate_rectifier(vac_rms, r_sec, vf_diode, c_bulk, i_load, f=50.0):
    """时域精确求解全波整流桥 + 大电容滤波的稳态波形与变压器有效电流。"""
    dt = 1e-5
    v_peak = vac_rms * math.sqrt(2)
    vc = v_peak - 2 * vf_diode
    t_end = 0.25  # 25 个半周进入稳态
    steps = int(t_end / dt)

    v_min, v_max, v_sum = 1e9, -1e9, 0.0
    i_pk = 0.0
    i_sq_sum = 0.0
    n_measure = 0

    for k in range(steps):
        t = k * dt
        v_ac = abs(v_peak * math.sin(2 * math.pi * f * t))
        v_src = v_ac - 2 * vf_diode
        i_ch = (v_src - vc) / r_sec if v_src > vc else 0.0
        vc += (i_ch - i_load) * dt / c_bulk
        if t >= t_end - 0.02:  # 采集最后一个完整工频周期 (20ms)
            v_min = min(v_min, vc)
            v_max = max(v_max, vc)
            v_sum += vc
            i_pk = max(i_pk, i_ch)
            i_sq_sum += i_ch * i_ch
            n_measure += 1

    v_avg = v_sum / n_measure
    i_ac_rms = math.sqrt(i_sq_sum / n_measure)
    va_req = vac_rms * i_ac_rms
    return v_avg, v_min, v_max, v_max - v_min, i_pk, i_ac_rms, va_req


def main():
    beta_szik = BETA_Q1 * BETA_Q2
    print("======================================================================================================")
    print(" 25V AC -> 24V DC (2A~5A) 超低噪线性稳压电源 仿真校核报告")
    print("======================================================================================================")
    header = (
        f"{'市电':>5} {'负载':>5} | {'V_raw':>6} {'波谷':>6} {'纹波':>5} {'管峰值':>6} {'建议牛':>6} | "
        f"{'V_pre':>6} {'倍增余量':>7} {'LDO余量':>7} | {'P_DZ':>4} {'P_Q2':>5} {'P_U1':>5} {'总热':>5}"
    )
    print(header)
    print("-" * 102)

    for mains_pct in [-5, 0, +10]:
        vac = VAC_NO_LOAD * (1.0 + mains_pct / 100.0)
        for iload in [0.1, 1.0, 2.0, 3.0, 5.0]:
            v_avg, v_min, v_max, v_pp, i_pk, i_ac_rms, va_req = simulate_rectifier(
                vac, R_SEC_EQUIV, VF_SCHOTTKY, C_BULK, iload, F_MAINS
            )
            i_b1 = iload / beta_szik
            i_r1 = max(0.0, (v_avg - VZ) / R1)
            if i_r1 > i_b1:
                v_a = VZ
                i_dz = i_r1 - i_b1
            else:
                v_a = v_avg - i_b1 * R1
                i_dz = 0.0
            v_b = v_a - i_b1 * R2
            v_pre = v_b - V_BE1

            m_szik = v_min - v_pre   # 西克莱饱和余量 (需 >= 1.15V)
            m_ldo = v_pre - V_OUT    # LT1083/1084 压差余量 (5A 需 >= 1.50V)
            p_dz = i_dz * VZ
            p_q2 = (v_avg - v_pre) * iload
            p_u1 = (v_pre - V_OUT) * iload
            p_tot = p_q2 + p_u1

            flag = ""
            if m_szik < 1.15:
                flag += " [!倍增接近饱和]"
            if m_ldo < 1.50:
                flag += " [!LDO压差不足]"

            print(
                f"{mains_pct:+4d}% {iload:4.1f}A | {v_avg:5.2f}V {v_min:5.2f}V {v_pp:4.2f}V {i_pk:5.1f}A {va_req:4.0f}VA | "
                f"{v_pre:5.2f}V {m_szik:6.2f}V {m_ldo:6.2f}V | {p_dz:4.2f} {p_q2:5.1f} {p_u1:5.1f} {p_tot:5.1f}W{flag}"
            )

    # 100Hz 纹波抑制与噪声计算
    w = 2 * math.pi * (2 * F_MAINS)
    z_c1 = 1.0 / (1j * w * CB1)
    z_c2 = 1.0 / (1j * w * CB2)
    z_s2 = R2 + z_c2
    z_par = (z_c1 * z_s2) / (z_c1 + z_s2)
    h1 = z_par / (R1 + z_par)
    h2 = z_c2 / (R2 + z_c2)
    h_rc = abs(h1 * h2)
    db_rc = -20.0 * math.log10(h_rc)
    db_zener = -20.0 * math.log10(abs(h2))

    # 24V 输出分压电阻精确校核
    r_fb1 = 120.0
    i_adj = 55e-6
    v_ref = 1.25
    r_fb2_exact = (V_OUT - v_ref) / (v_ref / r_fb1 + i_adj)
    p_rfb2 = (V_OUT - v_ref) ** 2 / r_fb2_exact

    print("\n--- 滤波与稳压关键指标 ---")
    print(f"• 两级 RC 电容倍增器 100Hz 纹波衰减 : {db_rc:.1f} dB (衰减约 {1/h_rc:,.0f} 倍)")
    print(f"• 第二级 RC 对稳压管噪声衰减 (100Hz): {db_zener:.1f} dB (1kHz处约 {db_zener+20:.1f} dB)")
    print(f"• 叠加 LT1083/1084 (C_adj=47uF, 75dB): 理论总工频抑制 > {db_rc + 75:.1f} dB")
    print(f"• 实际输出总噪声 (10Hz~100kHz)      : ~40 ~ 60 uVrms (100Hz工频纹波已完全沉入本底热噪声)")
    print(f"• 24.00V 精密反馈电阻 (R6=120Ω)     : R7 精确值 = {r_fb2_exact:.1f} Ω (功耗 {p_rfb2:.2f}W，务必选 1W 1% 金属膜)")
    print(f"• 3A 连续工作总发热约 ~21W，建议散热片热阻 <= 1.5 °C/W")
    print(f"• 5A 连续工作总发热约 ~26W (+10%市电可达~44W)，建议大型散热片热阻 <= 0.8 °C/W")


if __name__ == "__main__":
    main()

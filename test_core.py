# -*- coding: utf-8 -*-
"""核心算法自测：python3 test_core.py"""

import os
import sys
import tempfile

# Windows 控制台默认 cp936，直接 print 中文会 UnicodeEncodeError（CI 里尤其明显）
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import core
from core import (Recipe, Solute, BASE_PG, BASE_VG, NIC_FREEBASE, NIC_SALT)

PASS = FAIL = 0


def check(desc, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(u"  [OK]   %s" % desc)
    else:
        FAIL += 1
        print(u"  [FAIL] %s  %s" % (desc, extra))


def near(a, b, eps=1e-6):
    return abs(float(a) - float(b)) < eps


def demo():
    r = Recipe(u"测试配方")
    r.vg_ratio, r.pg_ratio = 70.0, 30.0
    r.add_solute(Solute(u"草莓香精", u"香精", 6.0, BASE_PG))
    r.add_solute(Solute(u"甜味剂", u"甜味剂", 0.5, BASE_PG))
    r.add_solute(Solute(u"WS-23", u"凉味剂", 1.0, BASE_PG))
    r.nic_target, r.nic_stock = 6.0, 100.0
    r.nic_type, r.nic_base = NIC_FREEBASE, BASE_PG
    r.nic_density = core.DENSITY_PG
    return r


# ---------------------------------------------------------------- 1. 尼古丁
print(u"\n[1] 尼古丁换算")
r = demo()
res = core.calc_by_volume(r, 100.0)
nic = [c for c in res.components if c.category == u"尼古丁"][0]
check(u"100ml 成品 / 100mg/ml 原液 / 目标 6mg/ml -> 需 6 ml", near(nic.volume, 6.0),
      u"实得 %.4f" % nic.volume)

r2 = demo()
r2.nic_stock = 50.0
res2 = core.calc_by_volume(r2, 30.0)
nic2 = [c for c in res2.components if c.category == u"尼古丁"][0]
check(u"30ml 成品 / 50mg/ml 原液 / 目标 6mg/ml -> 需 3.6 ml",
      near(nic2.volume, 3.6), u"实得 %.4f" % nic2.volume)

r3 = demo()
r3.nic_type, r3.nic_stock, r3.nic_target = NIC_SALT, 100.0, 30.0
res3 = core.calc_by_volume(r3, 10.0)
nic3 = [c for c in res3.components if c.category == u"尼古丁"][0]
check(u"尼古丁盐 100mg/ml / 目标 30mg/ml / 10ml -> 需 3 ml",
      near(nic3.volume, 3.0), u"实得 %.4f" % nic3.volume)

r4 = demo()
r4.nic_target, r4.nic_stock = 120.0, 100.0
res4 = core.calc_by_volume(r4, 10.0)
check(u"目标浓度高于原液时给出警告",
      any(u"无法达成" in w for w in res4.warnings), res4.warnings)

r5 = demo()
r5.nic_target = 0.0
res5 = core.calc_by_volume(r5, 30.0)
check(u"目标浓度 0 时不出现尼古丁组分",
      not any(c.category == u"尼古丁" for c in res5.components))

# ------------------------------------------------------- 2. VG/PG 自动补足
print(u"\n[2] VG/PG 自动补足（香精等按 PG 计）")
res = core.calc_by_volume(demo(), 100.0)
pg = res.get(u"PG(丙二醇)")
vg = res.get(u"VG(甘油)")
check(u"VG = 70 ml", near(vg.volume, 70.0), u"实得 %.4f" % vg.volume)
check(u"PG = 30 - (6 香精 + 0.5 甜 + 1 凉 + 6 尼古丁) = 16.5 ml",
      near(pg.volume, 16.5), u"实得 %.4f" % pg.volume)
check(u"各组分体积之和 = 成品体积 100 ml",
      near(sum(c.volume for c in res.components), 100.0),
      u"实得 %.6f" % sum(c.volume for c in res.components))
check(u"占比之和 = 100%",
      near(sum(c.percent for c in res.components), 100.0, 1e-6))

# VG 基溶质
rv = demo()
rv.add_solute(Solute(u"VG基添加剂", u"其他", 5.0, BASE_VG))
resv = core.calc_by_volume(rv, 100.0)
check(u"VG 基溶质 5% 时 VG 补足为 65 ml",
      near(resv.get(u"VG(甘油)").volume, 65.0),
      u"实得 %.4f" % resv.get(u"VG(甘油)").volume)
check(u"含 VG 基溶质后总体积仍为 100 ml",
      near(sum(c.volume for c in resv.components), 100.0))

# 无基底溶质（如水/伏特加）不占 VG 也不占 PG -> 会超总量，应有提示或总量>100
rn = demo()
rn.add_solute(Solute(u"蒸馏水", u"其他", 4.0, core.BASE_NONE, 1.0))
resn = core.calc_by_volume(rn, 100.0)
check(u"无基底溶质会使总体积超过 100（提示配方需自行调整）",
      sum(c.volume for c in resn.components) > 100.0 - 1e-9)

# PG 超量
rb = demo()
rb.vg_ratio, rb.pg_ratio = 95.0, 5.0
resb = core.calc_by_volume(rb, 100.0)
check(u"PG 基溶质超出目标 PG 占比时给出警告",
      any(u"PG 已超出" in w for w in resb.warnings), resb.warnings)
check(u"超量时 PG 体积为负（红色高亮提醒）",
      resb.get(u"PG(丙二醇)").volume < 0)

# 比例未归一
rr = demo()
rr.vg_ratio, rr.pg_ratio = 7.0, 3.0
resr = core.calc_by_volume(rr, 100.0)
check(u"VG/PG 写成 7:3 也能正确归一化（VG=70ml）",
      near(resr.get(u"VG(甘油)").volume, 70.0),
      u"实得 %.4f" % resr.get(u"VG(甘油)").volume)

# ---------------------------------------------------------------- 3. 重量
print(u"\n[3] 体积 <-> 重量")
res = core.calc_by_volume(demo(), 100.0)
check(u"VG 70ml 重量 = 70 * 1.261 = 88.27 g",
      near(res.get(u"VG(甘油)").weight, 70 * core.DENSITY_VG, 1e-6),
      u"实得 %.4f" % res.get(u"VG(甘油)").weight)
check(u"PG 16.5ml 重量 = 16.5 * 1.036 = 17.094 g",
      near(res.get(u"PG(丙二醇)").weight, 16.5 * core.DENSITY_PG, 1e-6))
check(u"总重量 = 各组分重量之和",
      near(res.total_weight, sum(c.weight for c in res.components), 1e-9))

expect_w = 70 * core.DENSITY_VG + 30 * core.DENSITY_PG
check(u"70/30 全 PG 基配方总重量 = %.4f g" % expect_w,
      near(res.total_weight, expect_w, 1e-6),
      u"实得 %.4f" % res.total_weight)

# 按重量反算
res_w = core.calc_by_weight(demo(), res.total_weight)
check(u"按总重量反推体积回到 100 ml",
      near(res_w.total_volume, 100.0, 1e-6),
      u"实得 %.6f" % res_w.total_volume)
check(u"按重量反推后 VG 体积仍为 70 ml",
      near(res_w.get(u"VG(甘油)").volume, 70.0, 1e-6))

# --------------------------------------------------- 4. 按任意组分反推
print(u"\n[4] 按组分反推（手上只有 X ml 香精）")
res_c = core.calc_by_component(demo(), u"草莓香精", 6.0)
check(u"6 ml 草莓香精(6%) -> 成品 100 ml",
      near(res_c.total_volume, 100.0, 1e-6),
      u"实得 %.6f" % res_c.total_volume)

res_c2 = core.calc_by_component(demo(), u"草莓香精", 3.0)
check(u"3 ml 草莓香精 -> 成品 50 ml",
      near(res_c2.total_volume, 50.0, 1e-6))
check(u"此时 VG = 35 ml", near(res_c2.get(u"VG(甘油)").volume, 35.0, 1e-6))
check(u"此时尼古丁 = 3 ml",
      near([c for c in res_c2.components if c.category == u"尼古丁"][0].volume,
           3.0, 1e-6))

# 按香精重量反推
w = 6.0 * core.DENSITY_PG
res_c3 = core.calc_by_component(demo(), u"草莓香精", w, is_weight=True)
check(u"按香精重量 %.4f g 反推 -> 成品 100 ml" % w,
      near(res_c3.total_volume, 100.0, 1e-6),
      u"实得 %.6f" % res_c3.total_volume)

# 按 VG 反推
res_c4 = core.calc_by_component(demo(), u"VG(甘油)", 70.0)
check(u"按 VG 70 ml 反推 -> 成品 100 ml",
      near(res_c4.total_volume, 100.0, 1e-6))

# 零用量组分不能反推
try:
    rz = demo()
    rz.add_solute(Solute(u"零用量", u"其他", 0.0, BASE_PG))
    core.calc_by_component(rz, u"零用量", 5.0)
    check(u"零用量组分反推应报错", False)
except ValueError:
    check(u"零用量组分反推正确报错", True)

try:
    core.calc_by_component(demo(), u"不存在的东西", 5.0)
    check(u"不存在组分反推应报错", False)
except ValueError:
    check(u"不存在组分反推正确报错", True)

# ---------------------------------------------------------- 5. 文件 I/O
print(u"\n[5] 配方 txt 导入 / 导出")
orig = demo()
orig.note = u"这是一条备注"
text = core.recipe_to_text(orig)
back = core.text_to_recipe(text)

check(u"名称往返一致", back.name == orig.name, back.name)
check(u"VG/PG 往返一致",
      near(back.vg_ratio, 70.0) and near(back.pg_ratio, 30.0))
check(u"溶质数量往返一致 (%d)" % len(orig.solutes),
      len(back.solutes) == len(orig.solutes))
check(u"溶质字段往返一致",
      back.solutes[0].name == u"草莓香精"
      and near(back.solutes[0].percent, 6.0)
      and back.solutes[0].base == BASE_PG)
check(u"尼古丁配置往返一致",
      near(back.nic_target, 6.0) and near(back.nic_stock, 100.0)
      and back.nic_type == NIC_FREEBASE and back.nic_base == BASE_PG)
check(u"备注往返一致", back.note == u"这是一条备注", back.note)

res_a = core.calc_by_volume(orig, 30.0)
res_b = core.calc_by_volume(back, 30.0)
check(u"往返后计算结果完全一致",
      all(near(x.volume, y.volume, 1e-9)
          for x, y in zip(res_a.components, res_b.components)))

# 落盘 / 读盘
tmp = tempfile.mkdtemp()
p = core.save_recipe(orig, os.path.join(tmp, u"测试配方.txt"))
loaded = core.load_recipe(p)
check(u"存盘再读取一致",
      loaded.name == orig.name and len(loaded.solutes) == len(orig.solutes))

core.save_recipe(demo(), os.path.join(tmp, u"第二个.txt"))
items = core.list_recipes(tmp)
check(u"配方库扫描到 2 个配方 (实得 %d)" % len(items), len(items) == 2)

# 手写容错
hand = u"""
# 手写的配方
[配方]
名称 = 手写测试
VG占比 = 60
PG占比 = 40

[尼古丁]
目标浓度 = 3
类型 = 尼古丁盐
原液浓度 = 50
原液基底 = PG

[溶质]
香精A | 香精 | 8
香精B|香精|2|PG|1.05
坏行没有竖线
"""
hr = core.text_to_recipe(hand)
check(u"手写文件解析：名称/比例", hr.name == u"手写测试"
      and near(hr.vg_ratio, 60.0) and near(hr.pg_ratio, 40.0))
check(u"手写文件解析：省略基底/密度也可 (2 个溶质，实得 %d)" % len(hr.solutes),
      len(hr.solutes) == 2)
check(u"省略基底默认 PG、密度默认 1.036",
      hr.solutes[0].base == BASE_PG and near(hr.solutes[0].density, core.DENSITY_PG))
check(u"手写文件解析：尼古丁盐 50mg/ml", hr.nic_type == NIC_SALT
      and near(hr.nic_stock, 50.0))
hres = core.calc_by_volume(hr, 100.0)
check(u"手写配方 3mg/ml 目标 / 50mg/ml 原液 -> 6 ml 尼古丁",
      near([c for c in hres.components if c.category == u"尼古丁"][0].volume, 6.0))

check(u"非法文件名会被清洗",
      "/" not in core.safe_filename(u"a/b:c*d") )

# --------------------------------------------------------- 6. 真实场景
print(u"\n[6] 端到端场景：30ml 70/30 6mg 成品")
r = demo()
res = core.calc_by_volume(r, 30.0)
by_name = dict((c.name, c) for c in res.components)
check(u"草莓香精 6% -> 1.80 ml", near(by_name[u"草莓香精"].volume, 1.8))
check(u"甜味剂 0.5% -> 0.15 ml", near(by_name[u"甜味剂"].volume, 0.15))
check(u"WS-23 1% -> 0.30 ml", near(by_name[u"WS-23"].volume, 0.30))
check(u"尼古丁 -> 1.80 ml",
      near([c for c in res.components if c.category == u"尼古丁"][0].volume, 1.8))
check(u"VG -> 21.00 ml", near(by_name[u"VG(甘油)"].volume, 21.0))
check(u"PG -> 4.95 ml", near(by_name[u"PG(丙二醇)"].volume, 4.95))
check(u"合计 30.00 ml", near(res.total_volume, 30.0))
check(u"尼古丁总量 = 180 mg", near(res.nic_actual * res.total_volume, 180.0))

avg = core.average_density(r)
check(u"平均密度介于 PG 与 VG 之间 (%.4f)" % avg,
      core.DENSITY_PG < avg < core.DENSITY_VG)

out = core.result_to_text(r, res, u"按成品体积 30 ml")
check(u"结果文本包含关键行",
      u"草莓香精" in out and u"合计" in out and u"VG(甘油)" in out)

print(u"\n" + u"=" * 52)
print(u"通过 %d / 失败 %d" % (PASS, FAIL))
print(u"=" * 52)
sys.exit(1 if FAIL else 0)

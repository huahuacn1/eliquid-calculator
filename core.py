# -*- coding: utf-8 -*-
"""
炼金大师 —— 电子烟油配方计算核心

设计要点
--------
1. 配方以「体积百分比」描述各溶质（占成品总体积的百分比）。
2. 香精 / 甜味剂 / 酸味剂 / 凉味剂 默认以 PG 为基底，其体积会计入 PG 总量；
   VG、PG 本身不写在溶质表里，而是根据目标 VG/PG 比例自动补足。
3. 尼古丁按「原液浓度 -> 目标浓度」换算体积，其基底(PG/VG)同样计入对应总量。
4. 所有计算走同一条路径：先算出每个组分的「体积系数」(每 1 ml 成品需要多少 ml)，
   再乘以成品体积。因此正算、按任意组分反算、体积/重量互换都是同一套逻辑。
"""

import os
import io

# ---------------------------------------------------------------- 默认密度
DENSITY_PG = 1.036   # g/ml
DENSITY_VG = 1.261   # g/ml

BASE_PG = "PG"
BASE_VG = "VG"
BASE_NONE = "无"

# 溶质类别（仅用于分组展示 / 默认基底推断）
CATEGORIES = ["香精", "甜味剂", "酸味剂", "凉味剂", "其他"]

NIC_FREEBASE = "游离碱"
NIC_SALT = "尼古丁盐"


def default_density(base):
    """按基底给出默认密度。"""
    if base == BASE_VG:
        return DENSITY_VG
    if base == BASE_PG:
        return DENSITY_PG
    return 1.0


class Solute(object):
    """一个自定义溶质（香精、甜味剂、酸味剂、凉味剂……）。"""

    def __init__(self, name, category="香精", percent=0.0,
                 base=BASE_PG, density=None):
        self.name = name
        self.category = category
        self.percent = float(percent)          # 占成品体积的百分比
        self.base = base                       # PG / VG / 无
        self.density = float(density) if density else default_density(base)

    def copy(self):
        return Solute(self.name, self.category, self.percent,
                      self.base, self.density)


class Recipe(object):
    """一份配方。"""

    def __init__(self, name="新配方"):
        self.name = name
        self.vg_ratio = 70.0                   # 成品目标 VG 体积占比 %
        self.pg_ratio = 30.0                   # 成品目标 PG 体积占比 %
        self.solutes = []                      # list[Solute]

        # 尼古丁
        self.nic_target = 6.0                  # 目标成品浓度 mg/ml
        self.nic_type = NIC_FREEBASE           # 游离碱 / 尼古丁盐
        self.nic_stock = 100.0                 # 原液浓度 mg/ml
        self.nic_base = BASE_PG                # 原液基底
        self.nic_density = DENSITY_PG          # 原液密度 g/ml

        self.note = ""

    # ------------------------------------------------------------ 便捷操作
    def add_solute(self, solute):
        self.solutes.append(solute)

    def remove_solute(self, index):
        if 0 <= index < len(self.solutes):
            del self.solutes[index]

    def copy(self):
        r = Recipe(self.name)
        r.vg_ratio, r.pg_ratio = self.vg_ratio, self.pg_ratio
        r.solutes = [s.copy() for s in self.solutes]
        r.nic_target, r.nic_type = self.nic_target, self.nic_type
        r.nic_stock, r.nic_base = self.nic_stock, self.nic_base
        r.nic_density, r.note = self.nic_density, self.note
        return r


# ============================================================ 计算引擎
class Component(object):
    """计算结果中的一个组分。"""

    def __init__(self, name, category, coef, density):
        self.name = name
        self.category = category
        self.coef = coef               # 每 1 ml 成品需要的 ml 数
        self.density = density
        self.volume = 0.0              # ml
        self.weight = 0.0              # g

    @property
    def percent(self):
        return self.coef * 100.0


def build_components(recipe):
    """
    把配方展开成组分列表（含自动补足的 VG / PG），并给出体积系数。

    返回 (components, warnings)
    """
    warnings = []
    comps = []

    used_pg = 0.0      # 已被其它溶质占用的 PG 体积系数
    used_vg = 0.0

    # --- 尼古丁 ---
    nic_coef = 0.0
    if recipe.nic_target > 0:
        if recipe.nic_stock <= 0:
            warnings.append("尼古丁原液浓度必须大于 0，已忽略尼古丁。")
        else:
            nic_coef = recipe.nic_target / recipe.nic_stock
            if nic_coef > 1.0:
                warnings.append(
                    "目标尼古丁浓度(%.4g mg/ml)高于原液浓度(%.4g mg/ml)，无法达成。"
                    % (recipe.nic_target, recipe.nic_stock))
            nic_name = "尼古丁(%s %.4g mg/ml)" % (recipe.nic_type, recipe.nic_stock)
            comps.append(Component(nic_name, "尼古丁", nic_coef, recipe.nic_density))
            if recipe.nic_base == BASE_PG:
                used_pg += nic_coef
            elif recipe.nic_base == BASE_VG:
                used_vg += nic_coef

    # --- 其它溶质 ---
    for s in recipe.solutes:
        coef = s.percent / 100.0
        comps.append(Component(s.name, s.category, coef, s.density))
        if s.base == BASE_PG:
            used_pg += coef
        elif s.base == BASE_VG:
            used_vg += coef

    # --- VG / PG 自动补足 ---
    total_ratio = recipe.vg_ratio + recipe.pg_ratio
    if total_ratio <= 0:
        warnings.append("VG/PG 比例未设置。")
        vg_need = pg_need = 0.0
    else:
        if abs(total_ratio - 100.0) > 1e-6:
            warnings.append("VG+PG 比例为 %.4g%%，已按该比例归一化处理。" % total_ratio)
        vg_need = recipe.vg_ratio / total_ratio
        pg_need = recipe.pg_ratio / total_ratio

    pg_fill = pg_need - used_pg
    vg_fill = vg_need - used_vg

    if pg_fill < -1e-9:
        warnings.append(
            "PG 已超出目标比例 %.2f%%（香精等 PG 基溶质过多），请降低 PG 基溶质用量或提高 PG 占比。"
            % (-pg_fill * 100.0))
    if vg_fill < -1e-9:
        warnings.append(
            "VG 已超出目标比例 %.2f%%，请降低 VG 基溶质用量或提高 VG 占比。"
            % (-vg_fill * 100.0))

    comps.append(Component("PG(丙二醇)", "基础液", pg_fill, DENSITY_PG))
    comps.append(Component("VG(甘油)", "基础液", vg_fill, DENSITY_VG))

    return comps, warnings


class Result(object):
    """一次配比计算的完整结果。"""

    def __init__(self):
        self.components = []
        self.total_volume = 0.0
        self.total_weight = 0.0
        self.warnings = []
        self.nic_actual = 0.0          # 实际成品尼古丁浓度 mg/ml

    def get(self, name):
        for c in self.components:
            if c.name == name:
                return c
        return None


def calc_by_volume(recipe, total_volume):
    """按成品体积(ml)计算各组分用量。"""
    comps, warnings = build_components(recipe)
    total_volume = float(total_volume)
    total_weight = 0.0
    for c in comps:
        c.volume = c.coef * total_volume
        c.weight = c.volume * c.density
        total_weight += c.weight

    res = Result()
    res.components = comps
    res.total_volume = total_volume
    res.total_weight = total_weight
    res.warnings = warnings
    res.nic_actual = recipe.nic_target
    return res


def calc_by_weight(recipe, total_weight):
    """按成品重量(g)计算：先由平均密度反推体积。"""
    comps, _ = build_components(recipe)
    avg_density = sum(c.coef * c.density for c in comps)
    if avg_density <= 0:
        raise ValueError("配方无效，无法由重量反推体积。")
    return calc_by_volume(recipe, float(total_weight) / avg_density)


def calc_by_component(recipe, comp_name, value, is_weight=False):
    """
    按某个组分的体积(ml)或重量(g)反推整份配方。
    例如：手上只有 8 ml 香精，问能做多少成品。
    """
    comps, warnings = build_components(recipe)
    target = None
    for c in comps:
        if c.name == comp_name:
            target = c
            break
    if target is None:
        raise ValueError("配方中找不到组分：%s" % comp_name)
    if target.coef <= 1e-12:
        raise ValueError("组分「%s」用量为 0，无法用它反推。" % comp_name)

    value = float(value)
    volume = value / target.density if is_weight else value
    return calc_by_volume(recipe, volume / target.coef)


def average_density(recipe):
    comps, _ = build_components(recipe)
    return sum(c.coef * c.density for c in comps)


# ============================================================ 配方文件 I/O
_SEC_RECIPE = "配方"
_SEC_NIC = "尼古丁"
_SEC_SOLUTE = "溶质"

_HEADER = u"""# 炼金大师 配方文件 (UTF-8)
# 溶质行格式： 名称 | 类别 | 体积百分比 | 基底(PG/VG/无) | 密度(g/ml)
"""


def recipe_to_text(recipe):
    """序列化为可读、可手工编辑的 txt。"""
    out = io.StringIO()
    out.write(_HEADER)
    out.write(u"\n[%s]\n" % _SEC_RECIPE)
    out.write(u"名称 = %s\n" % recipe.name)
    out.write(u"VG占比 = %s\n" % _num(recipe.vg_ratio))
    out.write(u"PG占比 = %s\n" % _num(recipe.pg_ratio))
    if recipe.note:
        out.write(u"备注 = %s\n" % recipe.note.replace("\n", " "))

    out.write(u"\n[%s]\n" % _SEC_NIC)
    out.write(u"目标浓度 = %s\n" % _num(recipe.nic_target))
    out.write(u"类型 = %s\n" % recipe.nic_type)
    out.write(u"原液浓度 = %s\n" % _num(recipe.nic_stock))
    out.write(u"原液基底 = %s\n" % recipe.nic_base)
    out.write(u"原液密度 = %s\n" % _num(recipe.nic_density))

    out.write(u"\n[%s]\n" % _SEC_SOLUTE)
    for s in recipe.solutes:
        out.write(u"%s | %s | %s | %s | %s\n" % (
            s.name, s.category, _num(s.percent), s.base, _num(s.density)))
    return out.getvalue()


def _num(v):
    """尽量输出简洁数字。"""
    f = float(v)
    if abs(f - round(f)) < 1e-9:
        return str(int(round(f)))
    return ("%.6f" % f).rstrip("0").rstrip(".")


def text_to_recipe(text):
    """解析 txt 为 Recipe。容错：忽略空行、# 注释、未知键。"""
    recipe = Recipe()
    recipe.solutes = []
    section = None

    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("//"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip()
            continue

        if section == _SEC_SOLUTE:
            parts = [p.strip() for p in line.split("|")]
            if len(parts) < 3:
                continue
            name = parts[0]
            category = parts[1] if len(parts) > 1 else "香精"
            percent = _to_float(parts[2], 0.0)
            base = parts[3] if len(parts) > 3 and parts[3] else BASE_PG
            density = _to_float(parts[4], default_density(base)) \
                if len(parts) > 4 and parts[4] else default_density(base)
            recipe.add_solute(Solute(name, category, percent, base, density))
            continue

        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key, val = key.strip(), val.strip()

        if section == _SEC_RECIPE:
            if key in (u"名称", "name"):
                recipe.name = val
            elif key in (u"VG占比", u"VG"):
                recipe.vg_ratio = _to_float(val, recipe.vg_ratio)
            elif key in (u"PG占比", u"PG"):
                recipe.pg_ratio = _to_float(val, recipe.pg_ratio)
            elif key in (u"备注", "note"):
                recipe.note = val
        elif section == _SEC_NIC:
            if key in (u"目标浓度", u"目标尼古丁浓度"):
                recipe.nic_target = _to_float(val, recipe.nic_target)
            elif key == u"类型":
                recipe.nic_type = val
            elif key == u"原液浓度":
                recipe.nic_stock = _to_float(val, recipe.nic_stock)
            elif key == u"原液基底":
                recipe.nic_base = val
            elif key == u"原液密度":
                recipe.nic_density = _to_float(val, recipe.nic_density)

    return recipe


def _to_float(s, default=0.0):
    try:
        return float(str(s).strip())
    except (TypeError, ValueError):
        return default


def save_recipe(recipe, path):
    with io.open(path, "w", encoding="utf-8") as f:
        f.write(recipe_to_text(recipe))
    return path


def load_recipe(path):
    with io.open(path, "r", encoding="utf-8") as f:
        recipe = text_to_recipe(f.read())
    if not recipe.name or recipe.name == "新配方":
        recipe.name = os.path.splitext(os.path.basename(path))[0]
    return recipe


def safe_filename(name):
    bad = '\\/:*?"<>|\n\r\t'
    out = "".join(("_" if ch in bad else ch) for ch in name).strip()
    return out or "配方"


def list_recipes(folder):
    """扫描目录下所有 .txt 配方，返回 [(显示名, 路径)]。"""
    items = []
    if not os.path.isdir(folder):
        return items
    for fn in sorted(os.listdir(folder)):
        if not fn.lower().endswith(".txt"):
            continue
        path = os.path.join(folder, fn)
        try:
            recipe = load_recipe(path)
            items.append((recipe.name, path))
        except Exception:
            items.append((os.path.splitext(fn)[0], path))
    return items


def result_to_text(recipe, res, mode_desc=""):
    """把计算结果导出为文本（便于复制/保存）。"""
    out = io.StringIO()
    out.write(u"配方：%s\n" % recipe.name)
    if mode_desc:
        out.write(u"计算方式：%s\n" % mode_desc)
    out.write(u"目标 VG/PG：%s / %s\n" % (_num(recipe.vg_ratio), _num(recipe.pg_ratio)))
    out.write(u"尼古丁：%s mg/ml（原液 %s %s mg/ml，基底 %s）\n" % (
        _num(recipe.nic_target), recipe.nic_type,
        _num(recipe.nic_stock), recipe.nic_base))
    out.write(u"\n%-26s %10s %10s %10s\n" % (u"组分", u"体积(ml)", u"重量(g)", u"占比(%)"))
    out.write(u"-" * 60 + u"\n")
    for c in res.components:
        out.write(u"%-26s %10.2f %10.2f %10.2f\n"
                  % (c.name, c.volume, c.weight, c.percent))
    out.write(u"-" * 60 + u"\n")
    out.write(u"%-26s %10.2f %10.2f %10.2f\n"
              % (u"合计", res.total_volume, res.total_weight, 100.0))
    if res.warnings:
        out.write(u"\n提示：\n")
        for w in res.warnings:
            out.write(u"  - %s\n" % w)
    return out.getvalue()

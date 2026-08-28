# -*- coding: utf-8 -*-
"""GUI 无头冒烟测试：验证界面能构建、各模式能切换、按钮回调不报错。"""

import os
import sys

# Windows 控制台默认 cp936，直接 print 中文会 UnicodeEncodeError
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import tkinter as tk
import app as appmod
import core

PASS = FAIL = 0


def check(desc, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(u"  [OK]   %s" % desc)
    else:
        FAIL += 1
        print(u"  [FAIL] %s  %s" % (desc, extra))


try:
    a = appmod.App()
except tk.TclError as exc:
    print(u"无法连接显示器，跳过 GUI 测试：%s" % exc)
    sys.exit(0)

# 无头环境不能弹模态框：默认让确认类弹窗直接返回「否/放弃改动」，
# 需要验证具体分支的用例会在局部临时替换。
appmod.messagebox.askyesnocancel = lambda *_a, **_k: False
appmod.messagebox.askyesno = lambda *_a, **_k: False
appmod.messagebox.showinfo = lambda *_a, **_k: None
appmod.messagebox.showwarning = lambda *_a, **_k: None

a.withdraw()          # macOS 下可见窗口的 update() 会阻塞等待事件
a.update_idletasks()
print(u"\n[GUI] 启动与默认计算")
check(u"窗口创建成功", a.winfo_exists())
check(u"默认载入示例配方 (%d 个溶质)" % len(a.recipe.solutes),
      len(a.recipe.solutes) == 5)
check(u"溶质表渲染 5 行", len(a.tree_sol.get_children()) == 5)
check(u"结果表有内容", len(a.tree_res.get_children()) > 0)
check(u"默认 30ml 计算成功", a.last_result is not None)

recipe, res, _desc = a.last_result
check(u"默认成品体积 30 ml", abs(res.total_volume - 30.0) < 1e-9)
check(u"结果最后一行是合计",
      a.tree_res.item(a.tree_res.get_children()[-1])["values"][0] == u"合计")

print(u"\n[GUI] 模式切换")
a.var_mode.set("weight")
a.on_mode_changed()
a.update_idletasks()
check(u"切到重量模式标签变化", u"重量" in a.lbl_amount.cget("text"),
      a.lbl_amount.cget("text"))
check(u"重量模式计算成功", a.last_result is not None)

a.var_amount.set("119.35")
a.calculate()
a.update_idletasks()
_r, res_w, _d = a.last_result
check(u"输入 119.35 g -> 体积约 100 ml", abs(res_w.total_volume - 100.0) < 0.05,
      u"实得 %.4f" % res_w.total_volume)

a.var_mode.set("component")
a.on_mode_changed()
a.update_idletasks()
check(u"切到组分反推模式，组分下拉有选项",
      len(a.cb_comp.cget("values")) > 0)
check(u"标签变为该组分用量", u"组分" in a.lbl_amount.cget("text"),
      a.lbl_amount.cget("text"))

a.var_comp.set(u"草莓香精")
a.var_amount.set("6")
a.var_comp_unit.set("ml")
a.calculate()
a.update_idletasks()
_r, res_c, _d = a.last_result
check(u"6ml 草莓香精(6%) -> 成品 100 ml",
      abs(res_c.total_volume - 100.0) < 1e-6, u"实得 %.4f" % res_c.total_volume)

a.var_comp_unit.set("g")
a.var_amount.set("%.6f" % (6.0 * core.DENSITY_PG))
a.calculate()
a.update_idletasks()
_r, res_cg, _d = a.last_result
check(u"按香精重量反推 -> 成品 100 ml",
      abs(res_cg.total_volume - 100.0) < 1e-4,
      u"实得 %.4f" % res_cg.total_volume)

a.var_mode.set("volume")
a.on_mode_changed()
a.var_amount.set("30")
a.calculate()
a.update_idletasks()
check(u"切回体积模式正常", abs(a.last_result[1].total_volume - 30.0) < 1e-9)

print(u"\n[GUI] 输入校验")
a.var_amount.set("0")
a.calculate()
a.update_idletasks()
check(u"数量为 0 时结果清空并提示", len(a.tree_res.get_children()) == 0)
a.var_amount.set("abc")
a.calculate()
a.update_idletasks()
check(u"非法输入不崩溃", a.winfo_exists())
a.var_amount.set("30")
a.calculate()

print(u"\n[GUI] VG/PG 互补与尼古丁联动")
a.var_vg.set("60")
a.autofill_pg()
a.update_idletasks()
check(u"VG=60 -> PG 自动补 40", a.var_pg.get() == "40", a.var_pg.get())

a.var_nic_base.set(core.BASE_VG)
a.on_nic_base_changed()
a.update_idletasks()
check(u"尼古丁基底切 VG -> 密度自动 1.261",
      abs(core._to_float(a.var_nic_density.get()) - core.DENSITY_VG) < 1e-9,
      a.var_nic_density.get())
a.var_nic_base.set(core.BASE_PG)
a.on_nic_base_changed()

a.var_vg.set("70")
a.var_pg.set("30")
a.calculate()

print(u"\n[GUI] 溶质增删改（直接操作模型）")
n0 = len(a.recipe.solutes)
a.recipe.add_solute(core.Solute(u"临时香精", u"香精", 2.0, core.BASE_PG))
a.refresh_solute_table()
a.calculate()
a.update_idletasks()
check(u"添加溶质后表格增行", len(a.tree_sol.get_children()) == n0 + 1)
check(u"新溶质进入结果", a.last_result[1].get(u"临时香精") is not None)

a.tree_sol.selection_set(str(n0))
a.move_solute(-1)
a.update_idletasks()
check(u"上移生效", a.recipe.solutes[n0 - 1].name == u"临时香精")

a.recipe.remove_solute(n0 - 1)
a.refresh_solute_table()
a.calculate()
a.update_idletasks()
check(u"删除溶质后恢复原数量", len(a.tree_sol.get_children()) == n0)

print(u"\n[GUI] 配方库读写")
import tempfile
tmp = tempfile.mkdtemp()
appmod.RECIPE_DIR = tmp
a.var_name.set(u"GUI测试配方")
a.save_current()
a.update_idletasks()
check(u"保存后配方库出现 1 项", len(a.recipe_items) == 1, a.recipe_items)
check(u"文件确实落盘",
      os.path.exists(os.path.join(tmp, u"GUI测试配方.txt")))

a.new_recipe()
a.update_idletasks()
check(u"新建配方后溶质清空", len(a.recipe.solutes) == 0)

a.recipe_list.selection_set(0)
a.on_pick_recipe()
a.update_idletasks()
check(u"从配方库点选后载入回来", a.recipe.name == u"GUI测试配方", a.recipe.name)
check(u"载入后溶质数量恢复", len(a.recipe.solutes) == n0, len(a.recipe.solutes))
check(u"载入后自动完成计算", a.last_result is not None)

print(u"\n[GUI] 新建配方自动入库")
tmp2 = tempfile.mkdtemp()
appmod.RECIPE_DIR = tmp2
a.refresh_recipe_list()
a.update_idletasks()
check(u"切到空目录后配方库为空", len(a.recipe_items) == 0)

a.new_recipe()
a.update_idletasks()
check(u"新建后配方名为「新配方」", a.recipe.name == u"新配方", a.recipe.name)
check(u"新建后文件已自动落盘",
      os.path.exists(os.path.join(tmp2, u"新配方.txt")))
check(u"新建后配方库出现 1 项", len(a.recipe_items) == 1, a.recipe_items)
check(u"新建后 current_path 已指向新文件", a.current_path is not None)
check(u"新建后该项在列表中被选中",
      a.recipe_list.curselection() == (0,), a.recipe_list.curselection())
check(u"新建后溶质为空", len(a.recipe.solutes) == 0)
check(u"新建后 VG/PG 为 70/30",
      a.var_vg.get() == "70" and a.var_pg.get() == "30")

a.new_recipe()
a.update_idletasks()
check(u"再次新建自动改名为「新配方 2」", a.recipe.name == u"新配方 2", a.recipe.name)
check(u"「新配方 2」也已落盘",
      os.path.exists(os.path.join(tmp2, u"新配方 2.txt")))
check(u"配方库现有 2 项", len(a.recipe_items) == 2, a.recipe_items)

a.new_recipe()
a.update_idletasks()
check(u"第三次新建为「新配方 3」", a.recipe.name == u"新配方 3", a.recipe.name)
check(u"原有的「新配方」未被覆盖",
      os.path.exists(os.path.join(tmp2, u"新配方.txt")))
check(u"配方库现有 3 项", len(a.recipe_items) == 3, a.recipe_items)

print(u"\n[GUI] 改名保存不留旧文件")
a.var_name.set(u"改名后的配方")
a.recipe.add_solute(core.Solute(u"某香精", u"香精", 5.0, core.BASE_PG))
a.refresh_solute_table()
a.save_current()
a.update_idletasks()
check(u"新名称文件已生成",
      os.path.exists(os.path.join(tmp2, u"改名后的配方.txt")))
check(u"旧的「新配方 3.txt」已删除",
      not os.path.exists(os.path.join(tmp2, u"新配方 3.txt")))
check(u"配方库仍是 3 项（未产生重复）", len(a.recipe_items) == 3, a.recipe_items)
check(u"改名后仍在列表中选中",
      a.recipe_list.curselection() != (), a.recipe_list.curselection())
reloaded = core.load_recipe(os.path.join(tmp2, u"改名后的配方.txt"))
check(u"改名后新增的溶质已存盘", len(reloaded.solutes) == 1, len(reloaded.solutes))

print(u"\n[GUI] 导入不会误删源文件")
outside = os.path.join(tempfile.mkdtemp(), u"外部配方.txt")
core.save_recipe(a.recipe, outside)
a.current_path = outside          # 模拟 import_recipe 之前的状态
a.current_path = None             # import_recipe 里会置空
a.var_name.set(u"导入后另存")
a.save_current()
a.update_idletasks()
check(u"外部源文件仍然存在（未被当成旧文件删除）", os.path.exists(outside))

print(u"\n[GUI] 未保存改动追踪 / 关闭提醒")
tmp3 = tempfile.mkdtemp()
appmod.RECIPE_DIR = tmp3
a.refresh_recipe_list()
a.new_recipe()
a.update_idletasks()
check(u"新建后无未保存改动", not a.is_dirty())
check(u"标题不带 * 标记", not a.title().endswith("*"), a.title())

a.var_vg.set("60")
a.var_pg.set("40")
a.calculate()
a.update_idletasks()
check(u"改了 VG/PG 后判定为脏", a.is_dirty())
check(u"标题出现 * 标记", a.title().endswith("*"), a.title())

a.save_current()
a.update_idletasks()
check(u"保存后回到干净状态", not a.is_dirty())
check(u"保存后 * 标记消失", not a.title().endswith("*"), a.title())

a.recipe.add_solute(core.Solute(u"新香精", u"香精", 3.0, core.BASE_PG))
a.refresh_solute_table()
a.calculate()
a.update_idletasks()
check(u"加溶质后判定为脏", a.is_dirty())
a.save_current()
check(u"保存后恢复干净", not a.is_dirty())

a.var_nic_target.set("12")
a.calculate()
check(u"改尼古丁浓度判定为脏", a.is_dirty())
a.var_name.set(u"改名测试")
check(u"改配方名判定为脏", a.is_dirty())
a.save_current()
a.update_idletasks()
check(u"改名保存后恢复干净", not a.is_dirty())

# 关闭流程：模拟三种回答
import tkinter.messagebox as mb
_orig_ask = mb.askyesnocancel
_orig_ask_mod = appmod.messagebox.askyesnocancel

a.var_vg.set("55")
a.calculate()
check(u"再次改动后为脏（准备测关闭）", a.is_dirty())

appmod.messagebox.askyesnocancel = lambda *_a, **_k: None      # 取消
closed = {"v": False}
_orig_destroy = a.destroy
a.destroy = lambda: closed.__setitem__("v", True)
a.on_close()
check(u"关闭时选「取消」-> 不退出", not closed["v"])
check(u"选取消后改动仍保留", a.is_dirty())

appmod.messagebox.askyesnocancel = lambda *_a, **_k: True      # 保存并退出
closed["v"] = False
a.on_close()
check(u"关闭时选「是」-> 已退出", closed["v"])
check(u"选「是」时改动已落盘", not a.is_dirty())
saved = core.load_recipe(a.current_path)
check(u"落盘内容含最新 VG=55", abs(saved.vg_ratio - 55.0) < 1e-9, saved.vg_ratio)

a.var_pg.set("45")
a.calculate()
appmod.messagebox.askyesnocancel = lambda *_a, **_k: False     # 不保存直接退出
closed["v"] = False
before = core.load_recipe(a.current_path).pg_ratio
a.on_close()
check(u"关闭时选「否」-> 已退出", closed["v"])
check(u"选「否」时磁盘内容未被改动",
      abs(core.load_recipe(a.current_path).pg_ratio - before) < 1e-9)

# 无改动时应直接关闭、不弹窗
a.mark_saved()
asked = {"n": 0}
def _count_ask(*_a, **_k):
    asked["n"] += 1
    return None
appmod.messagebox.askyesnocancel = _count_ask
closed["v"] = False
a.on_close()
check(u"无未保存改动时直接退出、不弹窗",
      closed["v"] and asked["n"] == 0, u"弹窗 %d 次" % asked["n"])

# 切换配方时的拦截
appmod.messagebox.askyesnocancel = lambda *_a, **_k: None      # 取消切换
a.destroy = _orig_destroy
p_keep = a.current_path
a.var_vg.set("66")
a.calculate()
a.refresh_recipe_list()
core.save_recipe(core.Recipe(u"另一个配方"), os.path.join(tmp3, u"另一个配方.txt"))
a.refresh_recipe_list()
idx_other = [i for i, (n, _p) in enumerate(a.recipe_items) if n == u"另一个配方"][0]
a.recipe_list.selection_clear(0, "end")
a.recipe_list.selection_set(idx_other)
a.on_pick_recipe()
a.update_idletasks()
check(u"切换配方选「取消」-> 仍停留在原配方",
      a.current_path == p_keep, a.current_path)
check(u"取消切换后改动保留", a.is_dirty())

appmod.messagebox.askyesnocancel = lambda *_a, **_k: False     # 放弃改动去切换
a.recipe_list.selection_clear(0, "end")
a.recipe_list.selection_set(idx_other)
a.on_pick_recipe()
a.update_idletasks()
check(u"切换配方选「否」-> 已切到新配方",
      a.recipe.name == u"另一个配方", a.recipe.name)
check(u"切换后为干净状态", not a.is_dirty())

# 新建时的拦截
a.var_vg.set("52")
a.calculate()
appmod.messagebox.askyesnocancel = lambda *_a, **_k: None
n_before = len(a.recipe_items)
a.new_recipe()
a.update_idletasks()
check(u"新建时选「取消」-> 未创建新配方",
      len(a.recipe_items) == n_before, len(a.recipe_items))
check(u"取消新建后改动保留", a.is_dirty())

appmod.messagebox.askyesnocancel = _orig_ask_mod

print(u"\n[GUI] 打包相关：便携目录与示例配方")
import stat
# 注意：前面的用例已把 appmod.RECIPE_DIR 改成临时目录，
# 这里要验证的是 resolve_recipe_dir() 的原始行为，重新求值。
_resolved = appmod.resolve_recipe_dir()
check(u"默认配方库在程序目录旁（便携）",
      os.path.basename(_resolved) == "recipes"
      and os.path.dirname(os.path.abspath(_resolved))
      == os.path.dirname(os.path.abspath(appmod.__file__)),
      _resolved)

_ro = tempfile.mkdtemp()
os.chmod(_ro, stat.S_IRUSR | stat.S_IXUSR)
check(u"只读目录被判为不可写",
      not appmod._writable(os.path.join(_ro, "recipes")))
os.chmod(_ro, stat.S_IRWXU)
check(u"可写目录被判为可写",
      appmod._writable(os.path.join(tempfile.mkdtemp(), "recipes")))

_ex = appmod.build_example_recipes()
check(u"内置 3 个示例配方", len(_ex) == 3, len(_ex))
_extmp = tempfile.mkdtemp()
_ok = True
for _r in _ex:
    _p = core.save_recipe(_r, os.path.join(
        _extmp, core.safe_filename(_r.name) + ".txt"))
    _b = core.load_recipe(_p)
    _res = core.calc_by_volume(_b, 30.0)
    if _b.name != _r.name or abs(
            sum(c.volume for c in _res.components) - 30.0) > 1e-9:
        _ok = False
check(u"示例配方均可往返且计算自洽", _ok)

appmod.RECIPE_DIR = tempfile.mkdtemp()
a.refresh_recipe_list()
check(u"空目录下配方库为 0", len(a.recipe_items) == 0)
a.seed_examples_if_empty()
a.update_idletasks()
check(u"空库时自动写入 3 个示例", len(a.recipe_items) == 3, a.recipe_items)
a.seed_examples_if_empty()
check(u"再次调用不会重复写入", len(a.recipe_items) == 3, len(a.recipe_items))

print(u"\n[GUI] 结果复制")
a.copy_result()
a.update_idletasks()
try:
    clip = a.clipboard_get()
    check(u"剪贴板含当前配方名", a.recipe.name in clip, clip[:40])
except tk.TclError:
    check(u"剪贴板不可用（无头环境），跳过", True)

a.destroy()

print(u"\n" + u"=" * 52)
print(u"通过 %d / 失败 %d" % (PASS, FAIL))
print(u"=" * 52)
sys.exit(1 if FAIL else 0)

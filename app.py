# -*- coding: utf-8 -*-
"""
炼金大师 —— 电子烟油配方计算器 (GUI)

运行：python3 app.py
"""

import os
import sys
from io import open as io_open
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import core
from core import (Recipe, Solute, BASE_PG, BASE_VG, BASE_NONE,
                  CATEGORIES, NIC_FREEBASE, NIC_SALT)

APP_TITLE = u"炼金大师 · 烟油配方计算器"


def app_dir():
    """程序所在目录（兼容 PyInstaller 打包）。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def _writable(folder):
    """探测目录是否真的可写（Program Files 下即使能建目录也可能写不进去）。"""
    try:
        if not os.path.isdir(folder):
            os.makedirs(folder)
        probe = os.path.join(folder, ".write_test")
        with io_open(probe, "w") as f:
            f.write(u"ok")
        os.remove(probe)
        return True
    except Exception:
        return False


def resolve_recipe_dir():
    """
    决定配方库位置。
    优先放在程序旁边（便携，拷走整个文件夹配方就跟着走）；
    若该位置不可写——比如 exe 被放进 C:\\Program Files 或从只读介质运行——
    则退回用户文档目录，避免保存配方时报权限错误。
    """
    portable = os.path.join(app_dir(), "recipes")
    if _writable(portable):
        return portable

    home = os.path.expanduser("~")
    for parent in (os.path.join(home, "Documents"),
                   os.path.join(home, u"文档"),
                   home):
        if os.path.isdir(parent):
            fallback = os.path.join(parent, u"炼金大师", "recipes")
            if _writable(fallback):
                return fallback
    return portable          # 都不行就还回原位置，让程序照常报错提示


RECIPE_DIR = resolve_recipe_dir()


def build_example_recipes():
    """首次运行时写入配方库的示例配方。"""
    a = Recipe(u"草莓奶昔 70VG")
    a.vg_ratio, a.pg_ratio = 70.0, 30.0
    a.add_solute(Solute(u"草莓香精", u"香精", 6.0, BASE_PG))
    a.add_solute(Solute(u"奶油香精", u"香精", 3.0, BASE_PG))
    a.add_solute(Solute(u"甜味剂 TFA", u"甜味剂", 0.5, BASE_PG))
    a.add_solute(Solute(u"WS-23 凉味剂", u"凉味剂", 1.0, BASE_PG))
    a.add_solute(Solute(u"苹果酸(酸味剂)", u"酸味剂", 0.3, BASE_PG))
    a.nic_target, a.nic_type, a.nic_stock = 6.0, NIC_FREEBASE, 100.0
    a.nic_base, a.nic_density = BASE_PG, core.DENSITY_PG
    a.note = u"经典口粮，适合雾化仓/滴油"

    b = Recipe(u"冰镇西瓜 盐30mg")
    b.vg_ratio, b.pg_ratio = 50.0, 50.0
    b.add_solute(Solute(u"西瓜香精", u"香精", 8.0, BASE_PG))
    b.add_solute(Solute(u"WS-23 凉味剂", u"凉味剂", 2.0, BASE_PG))
    b.add_solute(Solute(u"三氯蔗糖甜味剂", u"甜味剂", 0.8, BASE_PG))
    b.nic_target, b.nic_type, b.nic_stock = 30.0, NIC_SALT, 100.0
    b.nic_base, b.nic_density = BASE_PG, core.DENSITY_PG
    b.note = u"小烟适用，50/50 更好导油"

    c = Recipe(u"纯香测试 无尼古丁")
    c.vg_ratio, c.pg_ratio = 60.0, 40.0
    c.add_solute(Solute(u"待测香精", u"香精", 10.0, BASE_PG))
    c.nic_target = 0.0
    c.note = u"新香精单味测试用，不加尼古丁"

    return [a, b, c]


class App(tk.Tk):

    def __init__(self):
        tk.Tk.__init__(self)
        self.title(APP_TITLE)
        self.geometry("1080x720")
        self.minsize(940, 640)

        self.recipe = self._demo_recipe()
        self.recipe_items = []          # [(名称, 路径)]
        self.last_result = None
        self.current_path = None
        # 上次保存/载入时的配方文本快照，用于判断是否有未保存改动
        self._saved_snapshot = None

        self._build_ui()
        self.refresh_recipe_list()
        self.seed_examples_if_empty()
        self.load_recipe_into_form(self.recipe)
        self.calculate()
        self.mark_saved()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    # ------------------------------------------------------------ 示例配方
    def _demo_recipe(self):
        """启动时先显示的配方（取第一个示例）。"""
        return build_example_recipes()[0]

    # ================================================================ UI
    def _build_ui(self):
        """
        统一显式指定配色。
        必须这么做：macOS 深色模式下 Tk 8.5 的 clam 主题会继承系统深色背景，
        但前景色仍是深色，导致整个窗口看起来一片空白。
        """
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        BG = "#f2f4f7"        # 窗口底色
        PANEL = "#ffffff"     # 输入 / 表格底色
        FG = "#1b1f24"        # 主文字
        SUBFG = "#5a6570"     # 次要文字
        LINE = "#c3ccd5"      # 边框
        SEL = "#cfe2f5"       # 选中

        self.COLORS = dict(bg=BG, panel=PANEL, fg=FG, subfg=SUBFG,
                           line=LINE, sel=SEL)

        self.configure(background=BG)

        style.configure(".", background=BG, foreground=FG,
                        fieldbackground=PANEL, bordercolor=LINE,
                        lightcolor=BG, darkcolor=BG,
                        focuscolor=SEL, troughcolor=BG)
        style.configure("TFrame", background=BG)
        style.configure("TLabel", background=BG, foreground=FG)
        style.configure("TLabelframe", background=BG, bordercolor=LINE)
        style.configure("TLabelframe.Label", background=BG, foreground=FG)
        style.configure("TRadiobutton", background=BG, foreground=FG)
        style.map("TRadiobutton",
                  background=[("active", BG)], foreground=[("active", FG)])
        style.configure("TCheckbutton", background=BG, foreground=FG)

        style.configure("TButton", background="#e4e9ef", foreground=FG,
                        bordercolor=LINE, focusthickness=0, padding=(6, 3))
        style.map("TButton",
                  background=[("pressed", "#c9d3de"), ("active", "#d6dee7")],
                  foreground=[("disabled", SUBFG)])

        style.configure("TEntry", fieldbackground=PANEL, foreground=FG,
                        bordercolor=LINE, insertcolor=FG, padding=3)
        style.map("TEntry", fieldbackground=[("readonly", "#eef1f4")])

        style.configure("TCombobox", fieldbackground=PANEL, foreground=FG,
                        background="#e4e9ef", bordercolor=LINE,
                        arrowcolor=FG, padding=3)
        style.map("TCombobox",
                  fieldbackground=[("readonly", PANEL)],
                  foreground=[("readonly", FG)])
        # 下拉列表部分不走 ttk，需要单独设 option
        self.option_add("*TCombobox*Listbox.background", PANEL)
        self.option_add("*TCombobox*Listbox.foreground", FG)
        self.option_add("*TCombobox*Listbox.selectBackground", SEL)
        self.option_add("*TCombobox*Listbox.selectForeground", FG)

        style.configure("Treeview", background=PANEL, fieldbackground=PANEL,
                        foreground=FG, bordercolor=LINE, rowheight=24)
        style.configure("Treeview.Heading", background="#dde4ec",
                        foreground=FG, relief="flat", padding=(4, 4))
        style.map("Treeview.Heading", background=[("active", "#cfd8e3")])
        style.map("Treeview",
                  background=[("selected", SEL)], foreground=[("selected", FG)])

        style.configure("TScrollbar", background="#e4e9ef", troughcolor=BG,
                        bordercolor=LINE, arrowcolor=FG)

        root = ttk.Frame(self, padding=8)
        root.pack(fill="both", expand=True)

        # 左：配方库
        left = ttk.LabelFrame(root, text=u" 配方库 ", padding=6)
        left.pack(side="left", fill="y", padx=(0, 8))
        self._build_left(left)

        # 右：主区
        right = ttk.Frame(root)
        right.pack(side="left", fill="both", expand=True)

        self._build_recipe_editor(right)
        self._build_calc_panel(right)
        self._build_result(right)

        # 状态栏
        self.status = tk.StringVar(value=u"就绪")
        bar = ttk.Frame(self, padding=(10, 4))
        bar.pack(fill="x", side="bottom")
        ttk.Label(bar, textvariable=self.status,
                  foreground=self.COLORS["subfg"]).pack(side="left")

    # ---------------------------------------------------------- 左侧配方库
    def _build_left(self, parent):
        c = self.COLORS
        self.recipe_list = tk.Listbox(parent, width=24, height=22,
                                      exportselection=False,
                                      activestyle="dotbox",
                                      background=c["panel"],
                                      foreground=c["fg"],
                                      selectbackground=c["sel"],
                                      selectforeground=c["fg"],
                                      highlightthickness=1,
                                      highlightbackground=c["line"],
                                      relief="flat")
        self.recipe_list.pack(fill="both", expand=True)
        self.recipe_list.bind("<<ListboxSelect>>", self.on_pick_recipe)
        self.recipe_list.bind("<Double-Button-1>", self.on_pick_recipe)

        btns = ttk.Frame(parent)
        btns.pack(fill="x", pady=(6, 0))
        ttk.Button(btns, text=u"新建", width=8,
                   command=self.new_recipe).grid(row=0, column=0, padx=2, pady=2)
        ttk.Button(btns, text=u"保存", width=8,
                   command=self.save_current).grid(row=0, column=1, padx=2, pady=2)
        ttk.Button(btns, text=u"导入…", width=8,
                   command=self.import_recipe).grid(row=1, column=0, padx=2, pady=2)
        ttk.Button(btns, text=u"导出…", width=8,
                   command=self.export_recipe).grid(row=1, column=1, padx=2, pady=2)
        ttk.Button(btns, text=u"删除", width=8,
                   command=self.delete_recipe).grid(row=2, column=0, padx=2, pady=2)
        ttk.Button(btns, text=u"刷新", width=8,
                   command=self.refresh_recipe_list).grid(row=2, column=1, padx=2, pady=2)

    # ---------------------------------------------------------- 配方编辑区
    def _build_recipe_editor(self, parent):
        box = ttk.LabelFrame(parent, text=u" 配方设置 ", padding=8)
        box.pack(fill="x")

        # 第一行：名称 + VG/PG
        row = ttk.Frame(box)
        row.pack(fill="x", pady=(0, 6))
        ttk.Label(row, text=u"配方名称").pack(side="left")
        self.var_name = tk.StringVar()
        ttk.Entry(row, textvariable=self.var_name, width=26).pack(side="left", padx=(4, 16))

        ttk.Label(row, text=u"VG %").pack(side="left")
        self.var_vg = tk.StringVar()
        e_vg = ttk.Entry(row, textvariable=self.var_vg, width=7)
        e_vg.pack(side="left", padx=(4, 10))
        ttk.Label(row, text=u"PG %").pack(side="left")
        self.var_pg = tk.StringVar()
        e_pg = ttk.Entry(row, textvariable=self.var_pg, width=7)
        e_pg.pack(side="left", padx=(4, 10))
        ttk.Button(row, text=u"VG/PG 互补",
                   command=self.autofill_pg).pack(side="left", padx=4)

        for e in (e_vg, e_pg):
            e.bind("<FocusOut>", lambda _e: self.calculate())
            e.bind("<Return>", lambda _e: self.calculate())

        # 第二行：尼古丁
        nic = ttk.LabelFrame(box, text=u" 尼古丁 ", padding=6)
        nic.pack(fill="x", pady=(0, 6))

        ttk.Label(nic, text=u"目标浓度 mg/ml").grid(row=0, column=0, sticky="w")
        self.var_nic_target = tk.StringVar()
        e1 = ttk.Entry(nic, textvariable=self.var_nic_target, width=8)
        e1.grid(row=0, column=1, padx=(4, 14))

        ttk.Label(nic, text=u"原液类型").grid(row=0, column=2, sticky="w")
        self.var_nic_type = tk.StringVar()
        cb = ttk.Combobox(nic, textvariable=self.var_nic_type, width=10,
                          state="readonly", values=[NIC_FREEBASE, NIC_SALT])
        cb.grid(row=0, column=3, padx=(4, 14))
        cb.bind("<<ComboboxSelected>>", lambda _e: self.calculate())

        ttk.Label(nic, text=u"原液浓度 mg/ml").grid(row=0, column=4, sticky="w")
        self.var_nic_stock = tk.StringVar()
        e2 = ttk.Entry(nic, textvariable=self.var_nic_stock, width=8)
        e2.grid(row=0, column=5, padx=(4, 14))

        ttk.Label(nic, text=u"原液基底").grid(row=0, column=6, sticky="w")
        self.var_nic_base = tk.StringVar()
        cb2 = ttk.Combobox(nic, textvariable=self.var_nic_base, width=6,
                           state="readonly", values=[BASE_PG, BASE_VG, BASE_NONE])
        cb2.grid(row=0, column=7, padx=(4, 14))
        cb2.bind("<<ComboboxSelected>>", self.on_nic_base_changed)

        ttk.Label(nic, text=u"原液密度 g/ml").grid(row=0, column=8, sticky="w")
        self.var_nic_density = tk.StringVar()
        e3 = ttk.Entry(nic, textvariable=self.var_nic_density, width=8)
        e3.grid(row=0, column=9, padx=(4, 0))

        for e in (e1, e2, e3):
            e.bind("<FocusOut>", lambda _e: self.calculate())
            e.bind("<Return>", lambda _e: self.calculate())

        # 第三行：溶质表
        sol = ttk.Frame(box)
        sol.pack(fill="both", expand=True)

        cols = ("name", "category", "percent", "base", "density")
        self.tree_sol = ttk.Treeview(sol, columns=cols, show="headings", height=7)
        heads = [(u"溶质名称", 220), (u"类别", 90), (u"体积占比 %", 100),
                 (u"基底", 70), (u"密度 g/ml", 100)]
        for c, (t, w) in zip(cols, heads):
            self.tree_sol.heading(c, text=t)
            anchor = "w" if c in ("name", "category") else "e"
            self.tree_sol.column(c, width=w, anchor=anchor)
        self.tree_sol.pack(side="left", fill="both", expand=True)
        self.tree_sol.bind("<Double-Button-1>", lambda _e: self.edit_solute())

        sb = ttk.Scrollbar(sol, orient="vertical", command=self.tree_sol.yview)
        sb.pack(side="left", fill="y")
        self.tree_sol.configure(yscrollcommand=sb.set)

        sbtn = ttk.Frame(sol)
        sbtn.pack(side="left", fill="y", padx=(8, 0))
        ttk.Button(sbtn, text=u"添加溶质", width=11,
                   command=self.add_solute).pack(pady=2)
        ttk.Button(sbtn, text=u"编辑", width=11,
                   command=self.edit_solute).pack(pady=2)
        ttk.Button(sbtn, text=u"删除", width=11,
                   command=self.del_solute).pack(pady=2)
        ttk.Button(sbtn, text=u"上移", width=11,
                   command=lambda: self.move_solute(-1)).pack(pady=2)
        ttk.Button(sbtn, text=u"下移", width=11,
                   command=lambda: self.move_solute(1)).pack(pady=2)

    # ---------------------------------------------------------- 计算面板
    def _build_calc_panel(self, parent):
        box = ttk.LabelFrame(parent, text=u" 计算 ", padding=8)
        box.pack(fill="x", pady=(8, 0))

        self.var_mode = tk.StringVar(value="volume")
        modes = [(u"按成品体积 (ml)", "volume"),
                 (u"按成品重量 (g)", "weight"),
                 (u"按某个组分反推", "component")]
        for i, (label, val) in enumerate(modes):
            ttk.Radiobutton(box, text=label, value=val, variable=self.var_mode,
                            command=self.on_mode_changed).grid(
                row=0, column=i, sticky="w", padx=(0, 18))

        row = ttk.Frame(box)
        row.grid(row=1, column=0, columnspan=4, sticky="w", pady=(8, 0))

        self.lbl_amount = ttk.Label(row, text=u"成品体积 (ml)")
        self.lbl_amount.pack(side="left")
        self.var_amount = tk.StringVar(value="30")
        self.ent_amount = ttk.Entry(row, textvariable=self.var_amount, width=10)
        self.ent_amount.pack(side="left", padx=(4, 16))
        self.ent_amount.bind("<Return>", lambda _e: self.calculate())

        self.frm_comp = ttk.Frame(row)
        ttk.Label(self.frm_comp, text=u"组分").pack(side="left")
        self.var_comp = tk.StringVar()
        self.cb_comp = ttk.Combobox(self.frm_comp, textvariable=self.var_comp,
                                    width=26, state="readonly")
        self.cb_comp.pack(side="left", padx=(4, 12))
        self.var_comp_unit = tk.StringVar(value="ml")
        ttk.Radiobutton(self.frm_comp, text=u"体积 ml", value="ml",
                        variable=self.var_comp_unit,
                        command=self.calculate).pack(side="left")
        ttk.Radiobutton(self.frm_comp, text=u"重量 g", value="g",
                        variable=self.var_comp_unit,
                        command=self.calculate).pack(side="left", padx=(6, 12))
        self.cb_comp.bind("<<ComboboxSelected>>", lambda _e: self.calculate())

        ttk.Button(row, text=u"计 算", command=self.calculate).pack(side="left", padx=(8, 6))
        ttk.Button(row, text=u"复制结果", command=self.copy_result).pack(side="left", padx=4)
        ttk.Button(row, text=u"保存结果…", command=self.save_result).pack(side="left", padx=4)

    # ---------------------------------------------------------- 结果区
    def _build_result(self, parent):
        box = ttk.LabelFrame(parent, text=u" 配比结果 ", padding=8)
        box.pack(fill="both", expand=True, pady=(8, 0))

        cols = ("name", "volume", "weight", "percent")
        self.tree_res = ttk.Treeview(box, columns=cols, show="headings", height=11)
        for c, (t, w, a) in zip(cols, [(u"组分", 300, "w"), (u"体积 (ml)", 120, "e"),
                                       (u"重量 (g)", 120, "e"), (u"占比 (%)", 110, "e")]):
            self.tree_res.heading(c, text=t)
            self.tree_res.column(c, width=w, anchor=a)
        self.tree_res.pack(side="left", fill="both", expand=True)
        self.tree_res.tag_configure("base", foreground="#0a5c9e")
        self.tree_res.tag_configure("nic", foreground="#8a5000")
        self.tree_res.tag_configure("total", background="#dde4ec",
                                    foreground=self.COLORS["fg"])
        self.tree_res.tag_configure("bad", foreground="#c00000")

        sb = ttk.Scrollbar(box, orient="vertical", command=self.tree_res.yview)
        sb.pack(side="left", fill="y")
        self.tree_res.configure(yscrollcommand=sb.set)

        info = ttk.Frame(box)
        info.pack(side="left", fill="y", padx=(10, 0))
        self.var_summary = tk.StringVar()
        ttk.Label(info, textvariable=self.var_summary, justify="left",
                  anchor="nw", width=32).pack(fill="both", expand=True)
        self.txt_warn = tk.Text(info, width=32, height=6, wrap="word",
                                foreground="#b00000",
                                background=self.COLORS["bg"],
                                relief="flat", highlightthickness=0)
        self.txt_warn.pack(fill="x")
        self.txt_warn.configure(state="disabled")

    # ================================================== 表单 <-> 数据模型
    def load_recipe_into_form(self, recipe):
        self.recipe = recipe
        self.var_name.set(recipe.name)
        self.var_vg.set(core._num(recipe.vg_ratio))
        self.var_pg.set(core._num(recipe.pg_ratio))
        self.var_nic_target.set(core._num(recipe.nic_target))
        self.var_nic_type.set(recipe.nic_type)
        self.var_nic_stock.set(core._num(recipe.nic_stock))
        self.var_nic_base.set(recipe.nic_base)
        self.var_nic_density.set(core._num(recipe.nic_density))
        self.refresh_solute_table()

    def collect_form(self):
        """把界面输入写回 self.recipe。"""
        r = self.recipe
        r.name = self.var_name.get().strip() or u"未命名配方"
        r.vg_ratio = core._to_float(self.var_vg.get(), 0.0)
        r.pg_ratio = core._to_float(self.var_pg.get(), 0.0)
        r.nic_target = core._to_float(self.var_nic_target.get(), 0.0)
        r.nic_type = self.var_nic_type.get() or NIC_FREEBASE
        r.nic_stock = core._to_float(self.var_nic_stock.get(), 0.0)
        r.nic_base = self.var_nic_base.get() or BASE_PG
        r.nic_density = core._to_float(self.var_nic_density.get(),
                                       core.default_density(r.nic_base))
        return r

    def refresh_solute_table(self):
        self.tree_sol.delete(*self.tree_sol.get_children())
        for i, s in enumerate(self.recipe.solutes):
            self.tree_sol.insert("", "end", iid=str(i), values=(
                s.name, s.category, core._num(s.percent),
                s.base, core._num(s.density)))

    def selected_solute_index(self):
        sel = self.tree_sol.selection()
        return int(sel[0]) if sel else None

    # ================================================== 溶质增删改
    def add_solute(self):
        dlg = SoluteDialog(self, u"添加溶质")
        self.wait_window(dlg)
        if dlg.result:
            self.recipe.add_solute(dlg.result)
            self.refresh_solute_table()
            self.calculate()

    def edit_solute(self):
        idx = self.selected_solute_index()
        if idx is None:
            messagebox.showinfo(APP_TITLE, u"请先选中一个溶质。")
            return
        dlg = SoluteDialog(self, u"编辑溶质", self.recipe.solutes[idx])
        self.wait_window(dlg)
        if dlg.result:
            self.recipe.solutes[idx] = dlg.result
            self.refresh_solute_table()
            self.calculate()

    def del_solute(self):
        idx = self.selected_solute_index()
        if idx is None:
            messagebox.showinfo(APP_TITLE, u"请先选中一个溶质。")
            return
        name = self.recipe.solutes[idx].name
        if messagebox.askyesno(APP_TITLE, u"确定删除溶质「%s」？" % name):
            self.recipe.remove_solute(idx)
            self.refresh_solute_table()
            self.calculate()

    def move_solute(self, delta):
        idx = self.selected_solute_index()
        if idx is None:
            return
        new = idx + delta
        if not (0 <= new < len(self.recipe.solutes)):
            return
        arr = self.recipe.solutes
        arr[idx], arr[new] = arr[new], arr[idx]
        self.refresh_solute_table()
        self.tree_sol.selection_set(str(new))
        self.calculate()

    def autofill_pg(self):
        """由 VG 自动补足 PG（或反之）。"""
        vg = core._to_float(self.var_vg.get(), -1)
        if 0 <= vg <= 100:
            self.var_pg.set(core._num(100.0 - vg))
        else:
            pg = core._to_float(self.var_pg.get(), -1)
            if 0 <= pg <= 100:
                self.var_vg.set(core._num(100.0 - pg))
        self.calculate()

    def on_nic_base_changed(self, _e=None):
        base = self.var_nic_base.get()
        self.var_nic_density.set(core._num(core.default_density(base)))
        self.calculate()

    # ================================================== 计算
    def on_mode_changed(self):
        mode = self.var_mode.get()
        if mode == "component":
            self.lbl_amount.configure(text=u"该组分用量")
            # 放在数量输入框之后，用控件本身做锚点（避免依赖子控件顺序）
            self.frm_comp.pack(side="left", padx=(0, 10), after=self.ent_amount)
        else:
            self.frm_comp.pack_forget()
            self.lbl_amount.configure(
                text=u"成品体积 (ml)" if mode == "volume" else u"成品重量 (g)")
        self.calculate()

    def refresh_component_choices(self):
        comps, _ = core.build_components(self.collect_form())
        names = [c.name for c in comps if c.coef > 1e-12]
        self.cb_comp.configure(values=names)
        if self.var_comp.get() not in names:
            self.var_comp.set(names[0] if names else "")

    def calculate(self, _e=None):
        recipe = self.collect_form()
        self.refresh_component_choices()
        self.update_title()      # 输入变动后同步标题上的未保存标记

        amount = core._to_float(self.var_amount.get(), 0.0)
        if amount <= 0:
            self.show_result(None, u"请输入大于 0 的数量。")
            return

        mode = self.var_mode.get()
        try:
            if mode == "volume":
                res = core.calc_by_volume(recipe, amount)
                desc = u"按成品体积 %g ml" % amount
            elif mode == "weight":
                res = core.calc_by_weight(recipe, amount)
                desc = u"按成品重量 %g g" % amount
            else:
                name = self.var_comp.get()
                if not name:
                    self.show_result(None, u"请选择用于反推的组分。")
                    return
                is_w = (self.var_comp_unit.get() == "g")
                res = core.calc_by_component(recipe, name, amount, is_w)
                desc = u"按「%s」%g %s 反推" % (name, amount, "g" if is_w else "ml")
        except Exception as exc:
            self.show_result(None, unicode_str(exc))
            return

        self.last_result = (recipe, res, desc)
        self.show_result(res, None, desc)

    def show_result(self, res, error=None, desc=""):
        self.tree_res.delete(*self.tree_res.get_children())
        self.txt_warn.configure(state="normal")
        self.txt_warn.delete("1.0", "end")

        if res is None:
            self.var_summary.set(u"—")
            if error:
                self.txt_warn.insert("1.0", error)
                self.status.set(error)
            self.txt_warn.configure(state="disabled")
            return

        for c in res.components:
            tag = ""
            if c.category == u"基础液":
                tag = "base"
            elif c.category == u"尼古丁":
                tag = "nic"
            if c.volume < -1e-9:
                tag = "bad"
            self.tree_res.insert("", "end", tags=(tag,), values=(
                c.name, "%.2f" % c.volume, "%.2f" % c.weight, "%.2f" % c.percent))

        self.tree_res.insert("", "end", tags=("total",), values=(
            u"合计", "%.2f" % res.total_volume,
            "%.2f" % res.total_weight, "100.00"))

        avg = (res.total_weight / res.total_volume) if res.total_volume else 0.0
        nic_total = res.nic_actual * res.total_volume
        self.var_summary.set(
            u"成品体积：%.2f ml\n"
            u"成品重量：%.2f g\n"
            u"平均密度：%.4f g/ml\n"
            u"尼古丁浓度：%g mg/ml\n"
            u"尼古丁总量：%.1f mg\n"
            % (res.total_volume, res.total_weight, avg,
               res.nic_actual, nic_total))

        if res.warnings:
            self.txt_warn.insert("1.0", u"\n".join(u"• " + w for w in res.warnings))
        self.txt_warn.configure(state="disabled")
        self.status.set(u"%s —— 计算完成" % desc if desc else u"计算完成")

    # ================================================== 结果导出
    def copy_result(self):
        if not self.last_result:
            messagebox.showinfo(APP_TITLE, u"还没有可复制的结果。")
            return
        recipe, res, desc = self.last_result
        text = core.result_to_text(recipe, res, desc)
        self.clipboard_clear()
        self.clipboard_append(text)
        self.status.set(u"结果已复制到剪贴板")

    def save_result(self):
        if not self.last_result:
            messagebox.showinfo(APP_TITLE, u"还没有可保存的结果。")
            return
        recipe, res, desc = self.last_result
        path = filedialog.asksaveasfilename(
            title=u"保存计算结果", defaultextension=".txt",
            initialfile=core.safe_filename(recipe.name) + u"_配比.txt",
            filetypes=[(u"文本文件", "*.txt"), (u"所有文件", "*.*")])
        if not path:
            return
        with open(path, "w", encoding="utf-8") as f:
            f.write(core.result_to_text(recipe, res, desc))
        self.status.set(u"结果已保存：%s" % path)

    # ================================================== 未保存改动追踪
    def mark_saved(self):
        """把当前表单状态记为「已保存」基线。"""
        self._saved_snapshot = core.recipe_to_text(self.collect_form())
        self.update_title()

    def is_dirty(self):
        """当前表单与上次保存/载入时相比是否有改动。"""
        if self._saved_snapshot is None:
            return False
        return core.recipe_to_text(self.collect_form()) != self._saved_snapshot

    def update_title(self):
        """标题栏用 * 标示有未保存改动。"""
        try:
            name = self.collect_form().name
        except Exception:
            name = u""
        star = u" *" if self.is_dirty() else u""
        self.title(u"%s — %s%s" % (APP_TITLE, name, star))

    def confirm_discard(self, action_desc):
        """
        有未保存改动时询问用户。
        返回 True 表示可以继续（已保存或用户选择放弃），False 表示取消操作。
        """
        if not self.is_dirty():
            return True
        name = self.collect_form().name
        ans = messagebox.askyesnocancel(
            APP_TITLE,
            u"配方「%s」有未保存的修改。\n\n"
            u"是  = 保存后%s\n"
            u"否  = 不保存，直接%s\n"
            u"取消 = 留在当前配方" % (name, action_desc, action_desc))
        if ans is None:
            return False
        if ans:
            self.save_current()
            # 保存可能被用户在「是否覆盖」弹窗里取消
            return not self.is_dirty()
        return True

    def on_close(self):
        """关闭窗口前提醒保存。"""
        if not self.is_dirty():
            self.destroy()
            return
        name = self.collect_form().name
        ans = messagebox.askyesnocancel(
            APP_TITLE,
            u"配方「%s」有未保存的修改。\n\n"
            u"是  = 保存并退出\n"
            u"否  = 不保存，直接退出\n"
            u"取消 = 返回程序" % name)
        if ans is None:
            return
        if ans:
            self.save_current()
            if self.is_dirty():     # 保存没成功，别把改动弄丢
                return
        self.destroy()

    # ================================================== 配方库操作
    def refresh_recipe_list(self):
        if not os.path.isdir(RECIPE_DIR):
            os.makedirs(RECIPE_DIR)
        self.recipe_items = core.list_recipes(RECIPE_DIR)
        self.recipe_list.delete(0, "end")
        for name, _path in self.recipe_items:
            self.recipe_list.insert("end", name)
        self.status.set(u"配方库：%d 个配方" % len(self.recipe_items))

    def seed_examples_if_empty(self):
        """
        配方库为空时写入示例配方。
        单文件 exe 被单独拷到别处运行时 recipes 目录是空的，
        给几个例子比丢一个空列表给用户好。
        """
        if core.list_recipes(RECIPE_DIR):
            return
        try:
            if not os.path.isdir(RECIPE_DIR):
                os.makedirs(RECIPE_DIR)
            for r in build_example_recipes():
                core.save_recipe(
                    r, os.path.join(RECIPE_DIR,
                                    core.safe_filename(r.name) + ".txt"))
        except Exception:
            return          # 写不进去就算了，不影响使用
        self.refresh_recipe_list()

    def on_pick_recipe(self, _e=None):
        sel = self.recipe_list.curselection()
        if not sel:
            return
        name, path = self.recipe_items[sel[0]]
        # 已经是当前配方就不必提示（点选同一项 / 列表刷新触发）
        if self.current_path and os.path.abspath(path) == os.path.abspath(
                self.current_path) and not self.is_dirty():
            return
        if not self.confirm_discard(u"切换配方"):
            # 用户取消：把选中项还原回当前配方
            if self.current_path:
                self.select_recipe_in_list(self.current_path)
            return
        try:
            recipe = core.load_recipe(path)
        except Exception as exc:
            messagebox.showerror(APP_TITLE, u"读取配方失败：\n%s" % unicode_str(exc))
            return
        self.current_path = path
        self.load_recipe_into_form(recipe)
        self.calculate()
        self.mark_saved()
        self.status.set(u"已载入配方：%s" % name)

    def new_recipe(self):
        """新建一份空白配方，并立即保存进配方库。"""
        if not self.confirm_discard(u"新建配方"):
            return
        r = Recipe(self._unique_recipe_name(u"新配方"))
        r.vg_ratio, r.pg_ratio = 70.0, 30.0

        if not os.path.isdir(RECIPE_DIR):
            os.makedirs(RECIPE_DIR)
        path = os.path.join(RECIPE_DIR, core.safe_filename(r.name) + ".txt")
        core.save_recipe(r, path)

        self.current_path = path
        self.load_recipe_into_form(r)
        self.refresh_recipe_list()
        self.select_recipe_in_list(path)
        self.calculate()
        self.mark_saved()
        self.status.set(u"已新建并保存配方：%s" % r.name)

    def _unique_recipe_name(self, base):
        """避免与配方库中已有的名称/文件冲突：新配方、新配方 2、新配方 3…"""
        existing = set()
        if os.path.isdir(RECIPE_DIR):
            for name, _p in core.list_recipes(RECIPE_DIR):
                existing.add(name)

        def taken(n):
            return (n in existing or os.path.exists(
                os.path.join(RECIPE_DIR, core.safe_filename(n) + ".txt")))

        if not taken(base):
            return base
        i = 2
        while taken(u"%s %d" % (base, i)):
            i += 1
        return u"%s %d" % (base, i)

    def select_recipe_in_list(self, path):
        """在左侧列表中选中指定路径的配方。"""
        for i, (_name, p) in enumerate(self.recipe_items):
            if os.path.abspath(p) == os.path.abspath(path):
                self.recipe_list.selection_clear(0, "end")
                self.recipe_list.selection_set(i)
                self.recipe_list.see(i)
                return True
        return False

    def save_current(self):
        recipe = self.collect_form()
        if not os.path.isdir(RECIPE_DIR):
            os.makedirs(RECIPE_DIR)
        path = os.path.join(RECIPE_DIR,
                            core.safe_filename(recipe.name) + ".txt")
        if os.path.exists(path) and path != self.current_path:
            if not messagebox.askyesno(APP_TITLE, u"配方「%s」已存在，是否覆盖？"
                                       % recipe.name):
                return
        # 改了名字：把旧文件删掉，避免配方库里留下同一配方的两份
        old = self.current_path
        core.save_recipe(recipe, path)
        if old and os.path.abspath(old) != os.path.abspath(path) \
                and os.path.exists(old):
            try:
                os.remove(old)
            except OSError:
                pass
        self.current_path = path
        self.refresh_recipe_list()
        self.select_recipe_in_list(path)
        self.mark_saved()
        self.status.set(u"已保存到配方库：%s" % path)

    def import_recipe(self):
        if not self.confirm_discard(u"导入配方"):
            return
        path = filedialog.askopenfilename(
            title=u"导入配方 (txt)",
            filetypes=[(u"文本文件", "*.txt"), (u"所有文件", "*.*")])
        if not path:
            return
        try:
            recipe = core.load_recipe(path)
        except Exception as exc:
            messagebox.showerror(APP_TITLE, u"导入失败：\n%s" % unicode_str(exc))
            return
        # current_path 只用于指向配方库内的文件；导入的外部文件不算，
        # 否则 save_current 会把用户的源文件当成“改名前的旧文件”删掉。
        self.current_path = None
        self.load_recipe_into_form(recipe)
        self.calculate()
        # 先把导入的内容记为基线：用户选择不入库时，它相对源文件仍是「未改动」的，
        # 不该在下次关闭时又提示保存。
        self.mark_saved()
        if messagebox.askyesno(APP_TITLE, u"已导入「%s」，是否加入配方库？" % recipe.name):
            self.save_current()
        self.status.set(u"已导入配方：%s" % recipe.name)

    def export_recipe(self):
        recipe = self.collect_form()
        path = filedialog.asksaveasfilename(
            title=u"导出配方 (txt)", defaultextension=".txt",
            initialfile=core.safe_filename(recipe.name) + ".txt",
            filetypes=[(u"文本文件", "*.txt"), (u"所有文件", "*.*")])
        if not path:
            return
        core.save_recipe(recipe, path)
        self.status.set(u"已导出：%s" % path)

    def delete_recipe(self):
        sel = self.recipe_list.curselection()
        if not sel:
            messagebox.showinfo(APP_TITLE, u"请先在左侧选中要删除的配方。")
            return
        name, path = self.recipe_items[sel[0]]
        if not messagebox.askyesno(APP_TITLE, u"确定从配方库删除「%s」？\n（文件会被删除）" % name):
            return
        try:
            os.remove(path)
        except OSError as exc:
            messagebox.showerror(APP_TITLE, u"删除失败：\n%s" % unicode_str(exc))
            return
        if self.current_path == path:
            self.current_path = None
            # 文件已不存在，把当前编辑内容记为基线，
            # 免得退出时又提示保存、把刚删掉的配方写回来。
            self.mark_saved()
        self.refresh_recipe_list()
        self.status.set(u"已删除配方：%s" % name)


# ============================================================ 溶质对话框
class SoluteDialog(tk.Toplevel):

    def __init__(self, master, title, solute=None):
        tk.Toplevel.__init__(self, master)
        self.title(title)
        self.resizable(False, False)
        self.transient(master)
        self.result = None
        # 与主窗口同底色（深色模式下 Toplevel 默认会用系统深色背景）
        self.configure(background=master.COLORS["bg"])

        s = solute or Solute(u"", u"香精", 0.0, BASE_PG)

        frm = ttk.Frame(self, padding=12)
        frm.pack(fill="both", expand=True)

        ttk.Label(frm, text=u"名称").grid(row=0, column=0, sticky="w", pady=4)
        self.v_name = tk.StringVar(value=s.name)
        e_name = ttk.Entry(frm, textvariable=self.v_name, width=26)
        e_name.grid(row=0, column=1, sticky="w", pady=4)

        ttk.Label(frm, text=u"类别").grid(row=1, column=0, sticky="w", pady=4)
        self.v_cat = tk.StringVar(value=s.category)
        ttk.Combobox(frm, textvariable=self.v_cat, width=24, values=CATEGORIES
                     ).grid(row=1, column=1, sticky="w", pady=4)

        ttk.Label(frm, text=u"体积占比 %").grid(row=2, column=0, sticky="w", pady=4)
        self.v_pct = tk.StringVar(value=core._num(s.percent))
        ttk.Entry(frm, textvariable=self.v_pct, width=26
                  ).grid(row=2, column=1, sticky="w", pady=4)

        ttk.Label(frm, text=u"基底").grid(row=3, column=0, sticky="w", pady=4)
        self.v_base = tk.StringVar(value=s.base)
        cb = ttk.Combobox(frm, textvariable=self.v_base, width=24, state="readonly",
                          values=[BASE_PG, BASE_VG, BASE_NONE])
        cb.grid(row=3, column=1, sticky="w", pady=4)
        cb.bind("<<ComboboxSelected>>", self.on_base)

        ttk.Label(frm, text=u"密度 g/ml").grid(row=4, column=0, sticky="w", pady=4)
        self.v_den = tk.StringVar(value=core._num(s.density))
        ttk.Entry(frm, textvariable=self.v_den, width=26
                  ).grid(row=4, column=1, sticky="w", pady=4)

        ttk.Label(frm, foreground=master.COLORS["subfg"],
                  wraplength=300, justify="left",
                  text=u"提示：香精 / 甜味剂 / 酸味剂 / 凉味剂 一般以 PG 为基底，"
                       u"其体积会自动从 PG 总量中扣除。"
                  ).grid(row=5, column=0, columnspan=2, sticky="w", pady=(8, 4))

        btn = ttk.Frame(frm)
        btn.grid(row=6, column=0, columnspan=2, sticky="e", pady=(8, 0))
        ttk.Button(btn, text=u"确定", width=9, command=self.on_ok).pack(side="left", padx=4)
        ttk.Button(btn, text=u"取消", width=9, command=self.destroy).pack(side="left")

        self.bind("<Return>", lambda _e: self.on_ok())
        self.bind("<Escape>", lambda _e: self.destroy())
        e_name.focus_set()
        self.grab_set()

    def on_base(self, _e=None):
        self.v_den.set(core._num(core.default_density(self.v_base.get())))

    def on_ok(self):
        name = self.v_name.get().strip()
        if not name:
            messagebox.showwarning(APP_TITLE, u"请填写溶质名称。", parent=self)
            return
        pct = core._to_float(self.v_pct.get(), -1)
        if pct < 0:
            messagebox.showwarning(APP_TITLE, u"体积占比必须是 ≥ 0 的数字。", parent=self)
            return
        base = self.v_base.get() or BASE_PG
        den = core._to_float(self.v_den.get(), core.default_density(base))
        if den <= 0:
            messagebox.showwarning(APP_TITLE, u"密度必须大于 0。", parent=self)
            return
        self.result = Solute(name, self.v_cat.get().strip() or u"其他",
                             pct, base, den)
        self.destroy()


def unicode_str(obj):
    try:
        return str(obj)
    except Exception:
        return repr(obj)


def check_tk_version(root):
    """
    Tk 8.5 是 macOS 系统自带的老版本(8.5.9, 2010年)，在新版 macOS 的 Aqua 上
    有已知渲染缺陷：ttk 按钮/标签/表格画不出来，只剩窗口边框和滚动条。
    这里检测到就提示换用较新的 Python，而不是让用户面对一个空白窗口。
    """
    if root.tk.call("tk", "windowingsystem") != "aqua":
        return
    if float(root.tk.call("info", "tclversion")) >= 8.6:
        return

    patch = root.tk.call("info", "patchlevel")
    messagebox.showwarning(
        APP_TITLE,
        u"检测到 Tk %s（macOS 系统自带的旧版本）。\n\n"
        u"该版本在当前 macOS 上无法正常绘制界面控件，\n"
        u"窗口会显示为空白。\n\n"
        u"请改用较新的 Python 启动，例如：\n"
        u"    brew install python-tk\n"
        u"    python3.12 app.py\n\n"
        u"（Windows 上不受此问题影响，可正常使用。）" % patch)


def main():
    app = App()
    check_tk_version(app)
    app.mainloop()


if __name__ == "__main__":
    main()

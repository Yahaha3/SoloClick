# 点了么 · Windows 连点器

**点了么** 是一个 Windows 键盘 / 鼠标连点器：全局监听按键，按一下或按住，就按设定的间隔持续触发。
界面代号 **PUNCH** —— 打孔卡与瑞士栅格：纸白、纯黑粗线、零圆角、信号橙，字体即界面。

## 功能

- **多任务并行**：每个任务独立设置目标键、间隔（1–60000 ms）与触发模式。
- **单项启停**：每行最右侧的方块开关单独控制这一条；全局监听开着时，也能精准掐掉某一项。
- **全局监听 + F8**：任何窗口按 F8 暂停 / 恢复监听，暂停时 F8 依然有效。
- **触发模式**：`开关`（按一下开始，再按一下停止）、`按压`（按住连点，松开立即停止）。
- **互斥模式**：任一任务启动时自动停掉其他任务。
- **防死循环**：过滤 `LLKHF_INJECTED`，按 A 连点 A 不会自激。
- **窗口记忆**：退出时记住大小、位置与是否最大化；最小可缩到 320 × 220 的缩略图排版。
- **配置**：自动保存到本地，支持 JSON 导入 / 导出。
- **三种注入方式**：底部 `注入` 分段切换 **自动 / 系统 / 硬件**。自动 = 硬件可用就走硬件，否则系统模拟；系统 = 强制 SendInput；硬件 = 强制 Interception 驱动。左侧小方块亮橙表示驱动就绪，空心表示没装驱动或包里没带库。

## 运行与打包

```bash
pip install -r requirements.txt          # 内核 + 界面依赖（含可选的 interception-python）
python app/desktop.py                    # 开发运行
python -m PyInstaller DianLeMe.spec --noconfirm --clean   # 产出 dist/点了么.exe
```

打包时会检测 `interception` 是否可导入：装了就连硬件注入一起塞进 exe（约 +1.2 MB），没装也能正常出包，只是运行时没有硬件这一档。

开发时设置环境变量 `DIANLEME_DEBUG=1` 可打开 pywebview 调试输出。

## 交互

| 操作 | 说明 |
| --- | --- |
| 点击右上监听牌 / **F8** | 暂停或恢复全局监听（暂停时整块变橙并加斜纹） |
| 点击行右侧开关 | 单独启停这一条按键 |
| 双击行 / **E** | 编辑该任务 |
| **N** | 新建任务 |
| **DEL** 连按两次 | 删除选中任务 |
| **ESC** | 停止全部任务 |
| 拖拽四边四角 | 自由缩放窗口；宽度降到 700 px 以下自动切缩略图排版 |

## 文件

```
core.py                  Win32 低级键盘钩子 + 连点内核
app/desktop.py           pywebview 桥接、窗口几何、单项启停接口
app/index.html           PUNCH 界面骨架
app/punch.css            视觉与全部响应式断点
app/app.js               界面逻辑（有 pywebview 走内核，浏览器里走演示数据）
app/fonts/               子集化字体（Archivo Black + Noto Sans SC）
app/assets/dianleme.ico  应用图标
app/tools/fetch_fonts.py 文案改动后重新子集化字体，否则新字会回退系统字体
app/tools/make_icon.py   图标生成器
DianLeMe.spec            PyInstaller 打包配置
```

## 配置位置

- `%APPDATA%\DianLeMe\last.json` —— 任务列表与单项启停状态（version 3）
- `%APPDATA%\DianLeMe\window.json` —— 窗口矩形与最大化标记

旧版 `%APPDATA%\SoloClick` 会在首次启动时自动迁移到新目录。

## 硬件驱动注入

比 `SendInput` 更底层：直接往驱动层插入键盘事件，游戏的反作弊检测通常更宽松，也能绕开部分「只认真实硬件输入」的限制。

1. 安装驱动（只需一次，需要管理员权限）：到 [oblitum/Interception](https://github.com/oblitum/Interception/releases) 下载 release，解压后以管理员运行 `install-interception.exe /install`，**重启系统**。
2. 装好驱动后，`注入` 左侧的小方块会变成橙色实心，「硬件」这一档可点；不装驱动也能用，只是会一直走系统模拟。

驱动装好、库也在时，`自动` 模式会优先选硬件注入；任何一次发送失败都会自动回退到 `SendInput`，不会静默失效。

## 注意

- 目标窗口以管理员权限运行时，本程序也需要管理员权限才能模拟按键。
- 使用底层键盘钩子与模拟输入，个别杀毒软件可能误报，请添加信任。
- `gui.py` 是早期的 tkinter 版本，仅作参考，实际使用 `app/desktop.py` / `dist/点了么.exe`。

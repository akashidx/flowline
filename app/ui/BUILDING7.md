
## 验收资料与复现

- reference/review51.csv 保持原菜单、快捷菜单和窗口定义的顺序。预览版分类一列是历史值。请同时看实际观察、测试、限制三列。
- reference/controls71.csv 是 993 项控件的逐行复核。原 CSV 行号从 2 开始计，含标题行。证据中的 .local 路径、原始 GUI 截图及原调试目录是构建时本机索引，未打包开发过程目录或原程序。发行套件内的 Verification7 提供部分脱敏运行记录、文件散列与复核表。不应将源码行号视为永久链接。
- 在项目根目录先运行测试集 tests7/mapstudio7_view.py --solve 生成独立模型，再运行 tests7/map_controls71.py 和 tests7/tools71.py。这些脚本现在从 reference/controls71.csv 读取原始列，在各自的临时目录保存观察记录。保留原始字段和独立测试的归属。
- tests7/inp_copy71.py --solver 用应用的 5.1.010 求解器比较外部时序与内嵌时序。tests7/inp_verify71.py、tests7/inp_audit71.py 及 tests7/inp_bilingual7.py 覆盖设施组暂存、确认、取消与即时模式。tests7/inp_f1proof71.py 检查关闭 F1 后原窗口仍在，草稿未变。
- tests7/results_selection.py、results_parity.py、results_controls.py 的第一个参数是包含测试模型子目录的本地复核目录。可在本机开发环境通过 tools/source_check.py --engine --data --desktop --output 选定空目录生成。内含真实引擎结果，窗口对话框使用受控路径。另有 tests7/results_course.py 可测试教学课。
- 原版输出比对需要自行准备有权使用的 5.1.010 GUI 保存的 INP、OUT 和 HSF。tests7/actual51.py 定义了选定模型名、帧和热启动文件名。未附带原版安装包。外部校验文件及商业设计软件均不作为基本桌面功能的依赖。
- 自动测试要检查输出文件和内部断言。仅查桌面进程的退出码可能漏掉 smoke-error.txt。切勿向实体设备自动发送测试任务。

# 参与 Flowline · Contributing

## 反馈问题

请在 [Issues](https://github.com/akashidx/flowline/issues) 写明软件版本、Windows 版本、界面语言、复现步骤、期望与实际结果。计算问题请附单位、雨量时间步、报告时间步、对象 ID 及可复现的最小脱敏算例。优先用内置示例。请不要公开客户地块、受限制的数据、精确住址、私人路径、凭据或未获授权的工程。

## 修改代码

1. 从 main 建立分支。先看 [BUILDING.md](BUILDING.md)。
2. 小范围修改并交代使用情景。界面改动请同时检查中文、英文、键盘操作和窄窗口。
3. 执行 `py -3.11 -B -X utf8 tools/source_check.py`。计算逻辑改动附上复算命令、结果以及变化原因。不要用更新基准的方式掩盖不明差异。
4. 主页位于 `docs/`。两种语言各有静态入口，修改时请同步链接并复核移动端。可从仓库根目录运行 `py -3.11 -m http.server 8080 --bind 127.0.0.1 --directory docs`。
5. 提交 Pull Request 时列明已测试项目和未测试部分。保留来源与许可。请勿提交个人设置、构建目录、运行库、真实项目或数据包。

## English

Use a small anonymised example. Include version, language, units, reporting interval, steps and expected behaviour. Never upload secrets or client files. Check both languages, run the source checks and describe what you tested. Original contributions follow the project's [dual licensing terms](LICENSING.md). Keep third-party notices intact.

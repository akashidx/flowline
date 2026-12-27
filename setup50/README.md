# Flowline 6.3 · Windows 安装器

使用者请从 [Releases](https://github.com/akashidx/flowline/releases/tag/v6.3.0) 获取 Flowline-Setup-Windows.zip。开发者请先读 [源码构建说明](../BUILDING.md)。

此处保留 6.3 的 C# 安装、检查和维护工具源码，以及 Python 封装脚本。目录名沿用早期开发版本。程序安装到当前用户的目录，检查运行环境、文件清单和组件条款。使用者卸载前应先备份个人工程。

`setup50/build.py` 的输入是已制作好的完整桌面载荷 ZIP，包含程序、图集及其索引与清单。运行时需要 Windows x64、.NET Framework C# 编译器，并明确指定 `--version 6.3`。不要把面向终端用户的嵌套安装包或开发用资源包作为载荷。

构建器执行隔离的校验解包，对比文件清单及 SHA-256。这不覆盖真实安装、创建快捷方式、写入卸载登记或跨设备兼容性。发行前请在独立测试机上核查这些步骤。

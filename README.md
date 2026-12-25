# 久坐健康提醒（HealthReminder）

Windows 桌面久坐提醒工具，基于 Python + PySide6，数据全部保存在本机。

## v0.4.0 更新

- 删除账号同步功能，不再登录、不再读写 Token、不再发起云同步请求。
- 删除版本更新功能，程序内不再检查版本或下载更新。
- 删除习惯打卡功能。
- 将提醒管理并入提醒页：可直接添加、编辑、删除提醒，并保留暂停/继续、提前完成等操作。

## 功能

- **提醒**：在提醒页统一管理所有健康提醒；每条提醒独立倒计时，到期后右下角弹窗并在托盘中提示；未完成时每 3 分钟重复提醒。
- **健康小提示**：内置健康知识，可按小时轮换，也可自行增删改。
- **深呼吸**：4-7-8 呼吸引导，可设置练习时长。
- **设置**：通用设置、开机自启、提醒时间段总开关（时间段外自动暂停并切换红色托盘图标）。
- **托盘**：支持暂停/恢复所有提醒、打开发送提醒的主界面、退出。

## 运行环境

- Windows 10/11
- Python 3.12+
- 依赖见 `requirements.txt`

## 本地运行

```powershell
python -m pip install -r requirements.txt
python run.py
```

## 构建单文件 exe

```powershell
powershell -ExecutionPolicy Bypass -File build.ps1
```

构建产物：`dist\HealthReminder.exe`。

## 数据保存位置

- 数据库：`%USERPROFILE%\.health_reminder\health_reminder.db`
- 数据仅保存在本机；升级或卸载程序不会主动删除旧的提醒与设置数据。
- 旧版本遗留的账号同步与习惯打卡数据表不会被读取，也不会被主动删除。

## 下载

请前往仓库 Releases 页面手动下载最新的 `HealthReminder.exe`。程序已移除内置版本更新功能。

## 版本

当前版本：`v0.4.0`
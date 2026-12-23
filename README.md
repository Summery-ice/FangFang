# 糯铃 Mochime 5.0

一只住在 Windows 桌面上的小猫。她会沿窗沿散步，追毛线球，偶尔洗洗脸，困了就窝在任务栏角落打盹。基础互动无需账号、麦克风或 API Key。

## 运行

下载 [Mochime.exe](https://github.com/Summery-ice/Mochime/releases/download/v5.0.0/Mochime.exe)，放入可写文件夹，双击运行。适用于 Windows 10/11 x64。

升级前退出旧版，保留原文件夹内的 `mochime4.json` 和 `memory4.json`，用新版替换程序即可。

## 5.0 新变化

- **声音** · 内置 16 段本地音频，右键「声音与唤醒」可试听、调音量或关闭。日常语音在 23 点至次日 8 点静音。
- **作息** · 清晨伸懒腰，午后打盹，睡着时偶尔做梦。她会记住常被拖去的角落。
- **小秘密** · 沿头顶画半圆试试。右键「桌面生活」可设置生日，只需月日。还有一些彩蛋留给你发现。

## 和糯铃玩

| 操作 | 反应 |
| --- | --- |
| 单击、双击、长按 | 打开聊天、跳跃、害羞 |
| 快速连续点四下 | 转过身闹别扭，再偷偷回头 |
| 拖到窗口上沿、下沿或任务栏 | 松手停靠，拖走解除 |
| 打盹时将鼠标停在她身上 | 等约 1.5 秒，她会睁一只眼偷看 |
| 右键 → 桌面生活 | 跳到附近窗沿、追鼠标或毛线球，也能关闭自主行为 |
| 右键 → 糯铃的衣橱 | 星星发夹、樱桃蝴蝶结、薄荷围巾、月夜小帽 |
| 右键 → 陪我专注 | 选择专注时长，结束后休息五分钟 |

跳窗需要普通窗口露出足够宽的上沿，并在上方留出容纳小猫的空间。专注期间会暂停自主漫游。完整动作建议使用默认猫咪皮肤。

## 聊天与隐私

- 语音包由 Qwen3-TTS VoiceDesign 合成，播放无需模型或联网。聊天朗读和可选口令使用 Windows 语音组件，需相应语言和设备权限。麦克风默认关闭，唤醒仅当次有效。
- 作息偏好、上次见面时间和可选生日保存在本机配置中。

- 不填密钥时用本地短句回应。在偏好设置中配置兼容 Chat Completions 的接口后，聊天内容和上下文会发往所选服务商。
- 「跨天记住聊天」默认关闭。开启后输入「记住我喜欢看星星」可保存笔记。「糯铃的记忆」可编辑最近 30 条笔记，清空对话会单独删除最近五轮记录。笔记会随联网聊天发送。
- 配置中的 API Key 和已保存的记忆均为本地明文。不要分享配置文件、记忆文件或日志。

## 开发

Windows + Python 3.12。移动和窗沿跟随在 `life.py`，主程序在 `pet.py`，表情、动作和绘制在 `motion.py`。动画以实际经过时间推进，默认目标约 60 FPS，具体表现取决于设备。

```powershell
python -m pip install -r requirements.txt
python -X utf8 -m unittest -v test_chat
./buildvoice.ps1
python pet.py
```

打包命令与自动构建使用相同的资源。

```powershell
python -m PyInstaller --noconfirm Mochime.spec
Start-Process -FilePath .\dist\Mochime.exe -ArgumentList '--smoke-test' -Wait -PassThru
```

[MIT](LICENSE)

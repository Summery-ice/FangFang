# 糯铃 Mochime 2.0 · 星糖猫

原名 FangFang（方方）。从 1.x 升级时，退出旧程序，将 Mochime.exe 放在原配置文件所在目录即可。

一只住在 Windows 桌面上的小猫。鼠标移近时它会看向你，停一会儿就歪头。长按会害羞，双击会先蹲一下再跳起来。想让桌面露出来，可以切回透明流彩框。

![星糖猫的四种表情](screenshot.png)

## 运行

将 `Mochime.exe` 放进可写目录，双击运行。升级前先退出旧版，同目录的 `config.json` 会继续生效。右键糯铃打开偏好设置，确认标题中有 2.0。请按版本号选择 [Releases](https://github.com/Summery-ice/Mochime/releases) 中的附件，旧版不包含星糖猫。

| 操作 | 反馈 |
| --- | --- |
| 鼠标靠近、悬停 | 视线跟随、歪头 |
| 单击 | 开心并打开输入框，Enter 发送，Esc 收起输入框 |
| 双击 | 蓄力、腾空、落地回弹 |
| 长按约 0.65 秒 | 脸红、低头 |
| 拖动 | 惊讶，松开后记住位置 |
| 右键或托盘 | 试播表情、切换显示、复制回复、清空对话、回到主屏和退出 |

![动作演示](Mochime-2.0.gif)

## 外观和聊天

![偏好设置](settings.png)

- 两种造型、六套配色。轻柔模式关闭上下浮动和跳跃位移，减少动画刷新。流彩速度调到 0 可以固定颜色。
- 桌宠默认不主动联网。使用聊天功能时，在「聊天与连接」填写可信的 OpenAI 兼容 API 基地址、模型和密钥。自言自语默认关闭，启用后会定期调用模型，可能产生费用。
- 密钥以明文保存在本地 `config.json`。不要上传或分享这个文件。手动聊天保留最近五轮成功对话，清空对话、修改连接信息或退出时重置。
- 等待回复时会思考，回复时会动嘴。请求失败会显示委屈表情，并在没有新草稿时恢复原输入。
- 旧的 `sprites/<动作>` 整帧皮肤优先级最高，需包含 idle、happy、jump、shy。自定义表情可放在 `sprites/faces/<动作>`。若想看到完整的矢量动画，请移走自定义素材目录并重启。

## 开发

Windows + Python 3.12。主程序在 `pet.py`，表情、动作和绘制在 `motion.py`。动画以实际经过时间推进，默认目标约 60 FPS，具体表现取决于设备。

```powershell
python -m pip install -r requirements.txt
python -X utf8 -m unittest -v test_chat
python pet.py
```

打包命令与自动构建使用相同的资源。

```powershell
python -m PyInstaller --noconfirm --onefile --windowed --name Mochime --icon assets/starcat.ico --add-data "assets/faces;assets/faces" --add-data "assets/shadow.png;assets" --add-data "assets/sprite_base.png;assets" pet.py
Start-Process -FilePath .\dist\Mochime.exe -ArgumentList '--smoke-test' -Wait -PassThru
```

[MIT](LICENSE)

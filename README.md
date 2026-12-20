# muse-pc-agent

让 Muse 直接操作你的 Windows 电脑：一个小代理脚本就够了。

Muse 有自己的云电脑，能通过 Tailscale 连到你的服务器，唯独操作不了你自己的 Windows 电脑——电脑在内网里能 ping 通，但没开任何远程服务。这个代理补上入口：电脑上运行 `pc_agent.py`，Muse 就能通过 Tailscale 内网直接往你桌面写文件、执行命令、读日志，不用你复制命令、截图回传。

## 快速开始

1. 把本仓库地址发给你的 Muse，让它读这份 README，它就知道怎么用了
2. 按下面步骤装好 Python 和 Tailscale
3. 下载 `pc_agent.py` 运行，把口令粘贴发给 Muse

## 准备

### 1. 电脑装 Python

python.org 下载 Windows 版，安装时勾选 **Add python.exe to PATH**，一路下一步。装完打开命令提示符输入 `python --version`，能显示版本号就行。

### 2. 电脑加入 Tailscale

Tailscale 是免费的虚拟组网工具，把你的设备拉进一个私有内网，每台设备分一个 100 开头的内网 IP，设备之间像在同一局域网一样互通。

1. 打开 tailscale.com，点 Download 下载 Windows 版安装
2. 安装完右下角托盘出现 Tailscale 图标，右键点 Log in，用 Google/GitHub/微软账号登录（没有就先注册，免费版支持 100 台设备）
3. 登录成功后托盘图标变实心，右键菜单里能看到这台电脑的内网 IP，形如 `100.x.x.x`，记下来

### 3. Muse 加入同一个 Tailscale 网络

Muse 自带 Tailscale 客户端，不用装任何东西，直接对 Muse 说：

> 帮我加入 Tailscale 网络

Muse 会给你一个授权链接，点开后用**和电脑上同一个账号**登录，点批准（Approve）。批准后 Muse 就出现在你的 Tailscale 设备列表里，设备名是 muse。

注意两边必须是同一个账号，Muse 才能连到你的电脑。可以在 tailscale.com 的管理后台（Admin console）确认两台设备都在列表里、状态在线。

## 使用方法

1. 在本仓库页面点 `pc_agent.py`，再点右上角下载按钮，把文件下载到电脑。建议在桌面建个文件夹（比如「Muse工具」），把脚本放进去，别直接堆在桌面。
2. 在脚本所在文件夹的空白处按住 Shift 点右键，选「在此处打开 PowerShell 窗口」（或「在终端中打开」），输入下面命令回车运行。第一次运行防火墙弹窗点允许。运行后口令会自动复制到剪贴板，窗口不要关，关掉代理就停了：

   ```
   python pc_agent.py
   ```

3. 把口令粘贴发给 Muse，并告诉它你电脑的 Tailscale 内网 IP
4. Muse 通过内网调用接口，之后写文件、跑命令、读日志都不用你动手

### 建桌面快捷方式（免输命令）

1. 右键桌面空白处，选「新建 → 快捷方式」
2. 位置填下面这行（把路径换成你放脚本的实际位置），点下一步：

   ```
   python "C:\Users\你的用户名\Desktop\Muse工具\pc_agent.py"
   ```

3. 名称填「Muse代理」，点完成

之后双击桌面快捷方式就能启动，口令自动复制，粘贴发给 Muse 即可。注意旧代理窗口还开着时不要重复双击，端口会被占用，先关旧窗口。

代理窗口会实时打印 Muse 的每一步操作（执行了什么命令、读写了哪个文件），扫一眼就知道它在干什么；关掉窗口代理立即停止。

## 给 Muse 的说明

用户把本仓库发给你时，按下面方式调用他电脑上的代理：

- 地址：`http://<用户电脑的 Tailscale 内网 IP>:17321`
- 认证：请求头 `X-Token: <用户发的口令>`
- 接口（均为 POST，JSON body）：
  - `/run`：`{"cmd": "PowerShell 命令", "timeout": 120}`，返回 `{"code", "out", "err"}`
  - `/write`：`{"path": "C:\\...\\文件", "content_b64": "base64 内容"}`，返回 `{"ok", "bytes"}`
  - `/read`：`{"path": "C:\\...\\文件"}`，返回 `{"content_b64": "..."}`（文件尾部最多 200KB）
- Muse 云电脑直连内网 IP 会被拦，必须走 Tailscale 代理：把 `HTTPS_PROXY` 的端口换成 3130 作为 HTTP 代理，或用 socat 的 PROXY 方式转发 TCP。示例：

  ```bash
  tunnel_proxy="${HTTPS_PROXY%:*}:3130"
  curl --proxy "$tunnel_proxy" -X POST "http://100.x.x.x:17321/run" \
    -H "X-Token: 口令" -H "Content-Type: application/json" \
    -d '{"cmd":"hostname"}'
  ```

- 首次连接某个内网 IP 需要用户批准，等待即可，不要超时重试
- 口令每次启动随机生成，连接失败先让用户确认代理窗口还开着、口令是不是最新的
- 能执行命令等于能操作电脑：删除文件、改系统设置前先和用户确认范围

## 连不上怎么办

Muse 显示已加入 tailnet、状态 Connected，不代表隧道一定通。第一次连接你电脑的内网 IP 时，Muse 聊天里会弹批准请求，必须点批准后隧道才放行；没批准或批准卡没弹出来时，Muse 那边连任何端口都返回 Empty reply，看起来像只能看设备列表、什么都连不上。

排查顺序：

1. 让 Muse 先发起一次连接，你留意聊天里的批准弹窗，点批准后再让它重试
2. 确认电脑和 Muse 在同一个 Tailscale 账号下、后台设备列表里都在线
3. 确认代理窗口开着、口令是最新的
4. 以上都对还 Empty reply，就是 Muse 那条隧道本身故障，自己修不了，向官方反馈；临时可用一台已在 tailnet 里的 VPS 当跳板转发

## 安全说明

- 只接受 Tailscale 内网（100.x）来源，公网连不进来
- 口令每次启动随机生成，关掉窗口即失效
- 不用时关掉窗口，电脑恢复原样
- 口令只发给自己的 Muse，别外传

## 实测能干什么

- 改系统设置、注册表（把 Win11 右键菜单改回 Win10 经典样式）
- 装软件、整理文件、批量改名
- 写脚本直接运行并读回日志
- 查进程占用、看系统日志排查问题
- 连手机 adb 操作

限制：需要管理员确认的 UAC 弹窗还得自己点；图形界面点按钮做不了，走命令和配置文件。

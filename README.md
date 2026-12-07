# Holo QQ 机器人

基于 QQ 官方开放平台（[botpy](https://github.com/tencent-connect/botpy)）的群聊 / 私聊机器人。

## 功能

群里 @ 机器人（私聊直接发）即可触发：

- **聊天**：`@咱 + 文字` 使用 DeepSeek 官方 API 的 `deepseek-flash` 对话，带上下文记忆；使用低强度思考，模型可按需联网搜索、阅读网页链接，回复附引用来源，仅发送最终答案。`@咱 清空对话` 重置记忆
- **识图**：`@咱 + 图片 + 问题` 可描述图片、读取截图文字、分析图表；只发图片时默认描述内容。每次最多 4 张、每张不超过 10 MB；GIF 读取首帧。最近 8 张图片保留供追问使用。
- **今日运势**：`@咱 今日运势`，同人同天结果固定
- **随机二次元图**：`@咱 来张图` / `二次元`，优先樱花 API，失败自动使用 Lolicon（`r18=0`）；先下载、校验图片再通过本地图片服务发送。「今日运势」配图使用相同图源。
- **Pixiv 搜图**：`@咱 搜索P站 标签`，按标签随机取一张 Pixiv 全年龄作品（需配置图片服务）
- **AI 生图**：`@咱 画图 描述`（如「画图 戴帽子的猫」）；可附最多 4 张参考图
- **查卡组**：`@咱 查卡组 [轮换/无限] [卡组类型]`，从 [SVWB Meta](https://svwbmeta.com/) 获取公开高分天梯构筑与卡表
- **卡组梯度**：`@咱 卡组梯度 [轮换/无限]`，查看 [SVWB Meta](https://svwbmeta.com/) 当前梯度表
- **饼图**：`@咱 饼图`，只查指定模式（轮换），合图展示七职业 CR 达标占比及榜单最高、最低 CR。统计门槛与网站一致；图内注明更新时间和来源。这是高分榜样本分布，不是全服使用率或胜率。使用现有图片服务，菜单不新增按钮。
  饼图为完整圆形，各扇区使用网站同款职业主战者头像；头像在同步时缓存到本地，查询时无需联网下载。
- **Mod 工具**：点击菜单“Mod工具”或发送 `@咱 Mod工具`，获取 [卡图工坊仓库](https://github.com/PumpkinGrea/svwb-mod-lab)和发行版下载地址
- **查卡条件筛选**：`@咱 查卡 皇221`，按职业、费用、攻击、生命查从者；职业简称为妖/皇/法/龙/梦/教/鱼，对应全称也可用。`皇221` 即皇家护卫 2 费 2/1，10 费等两位数字请写为 `皇家护卫 10 2 1`
- **查游戏王卡**：`@咱 查游戏王卡 卡名`，查询中文卡名、日英文名、种类、数值、效果与官方密码，例如 `@咱 查游戏王卡 青眼白龙`
- **猜卡**：`@咱 猜卡`，随机截取卡图猜名称；10 分钟内用 `@咱 猜 卡名` 作答，可发送 `猜卡提示` 或 `换一张猜卡`
- **镜像**：`@咱 镜像` + 一张图，左右对称（支持 GIF）
- **幻影坦克**：`@咱 幻影坦克` + 两张图
- **小工具**：随机数 / 掷骰子 / 抛硬币 / 选择 / 复读 / 在吗 / 菜单

## 配置

- `config.yaml`：appid、secret、图片服务设置（**含密钥，不入库**）
- `config_secret.py`：DeepSeek 官方、生图中转站的 API key（**含密钥，不入库**）

两者都已在 `.gitignore` 里，部署时需单独上传。

## 本地运行

```bash
python -m venv .venv
.venv/Scripts/activate          # Windows
pip install -r requirements.txt
python bot.py
```

镜像/幻影坦克/Pixiv 搜图要让公网能拉到本机生成或转存的图。本地开发用内网穿透（如 cpolar）：

```bash
cpolar http 9900
# 把得到的 https://xxxx.cpolar.cn 填进 config.yaml 的 img_public_base（末尾无斜杠）
```

> 不配 `img_public_base` 且非服务器环境时，镜像/幻影坦克自动关闭，其它功能照常。

## 部署到 Linux 服务器（有公网 IP，推荐）

服务器本身在公网，**无需内网穿透**。

1. 装环境并安装依赖
   ```bash
   sudo apt update && sudo apt install -y python3 python3-venv python3-pip
   cd ~/holo
   python3 -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. 上传 `config.yaml` 和 `config_secret.py`（被 gitignore，不会随仓库带过来）。
   `config.yaml` 里 `img_public_base` **留空即可**——程序会自动探测服务器公网 IP，
   拼成 `http://<公网IP>:9900`。若有域名 + Nginx，可手动填 `https://你的域名`。

3. **放行端口**：云厂商安全组放行 `9900`；服务器防火墙 `sudo ufw allow 9900`。
   （镜像/幻影坦克需要 QQ 服务器能访问这个端口来拉图。）

4. 常驻运行（用自带的 systemd 模板）
   ```bash
   # 编辑 holobot.service，把 <USER> 和路径换成你的真实值
   sudo cp holobot.service /etc/systemd/system/holobot.service
   sudo systemctl daemon-reload
   sudo systemctl enable --now holobot
   sudo systemctl status holobot       # 查看状态
   journalctl -u holobot -f            # 实时日志
   ```
   改代码后：`sudo systemctl restart holobot`

> 部署完成后的日常运维命令（查日志、重启、更新代码、排查）见 [OPS.md](OPS.md)。

## 架构

```
QQ 开放平台 ── WebSocket ──> bot.py (botpy 事件循环)
                                │
                ┌───────────────┼────────────────┬──────────────┐
            handle_text     ai_module          图片功能       image_host
            （运势/工具/    （DeepSeek 文本对话） acg/gpt_draw   （本机起 HTTP
              菜单）                            pic_handle       托管处理后的图，
                                              （镜像/坦克）     供 QQ 拉取）
```

- **发图限制**：官方平台发图只收**公网 jpg/png URL**，不收 base64/本地文件。
  生图返回公网 URL；随机图、Pixiv 搜图先下载到服务器，镜像/幻影坦克在本地生成，均经 `image_host` 暴露。
- **上传重试**：群聊和私聊图片上传遇到网络异常或缺少有效 `file_info` 时，最多尝试 3 次，间隔 2、4 秒；明确拒绝不重试。只重传同一图片，不重新调用绘图接口，也不重试消息发送。绘图成功但上传失败时会单独提示。
- **防阻塞**：botpy 是单线程异步循环，所有同步网络/图像调用都用 `asyncio.to_thread` 包装。
- **未迁移**（受官方平台能力限制）：非 @ 的关键词自动回复（收不到未 @ 的群消息）、
  启动群发公告（无群列表 API、不能主动群发）。
```

# ICERX · 美国核能发电研究台

[English](../README.md) · [数据口径](../DATA.md) · [贡献说明](../CONTRIBUTING.md)

用美国能源信息署（EIA）的全国汇总数据，区分民用核电的**净发电量**
与**占全国净发电量的比例**。默认浏览随软件附带、经校验的官方数据版本；
安装依赖后，本地浏览、计算和导出不需要外网、API Key 或额外数据库。

## 启动

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install .
uvicorn nuclear_api:app --host 127.0.0.1 --port 8000
```

浏览器打开 `http://127.0.0.1:8000/`。可选择月度、完整年度、同月截止的
年初至今（YTD），以及滚动 12 个月。右侧可以查看采集时间、可用数据范围与
校验值。若要更新到当前 EIA 数据，在左侧选择 **Request latest from EIA**；
系统会说明结果是新拉取、近期缓存或上游不可用时使用的旧缓存。
CSV 导出只含数据行；JSON 保留来源与校验信息。

```sh
nuclear-value-chain --frozen --ytd 3 --through-month 8 --json
nuclear-value-chain --frozen --rolling12 6
curl --fail-with-body 'http://127.0.0.1:8000/v1/frozen/generation?grain=ytd&limit=3&through_month=8'
```

YTD 的每年都使用从一月开始的相同截止月份。滚动 12 个月的同比对照为
一年前结束的另一完整 12 个月窗口。缺月不会被插值，比较窗口不完整时，
同比为缺失值。本项目只分析全国电量，不提供电站、燃料、运行、供应或
安全数据；也不预测发电量。

## 许可证

本分支中项目版权人拥有的代码与文档，自 2026-12-22 起采用
[MIT + No Claude（MITNC-1.0）](../LICENSE)，SPDX 自定义标识为
`LicenseRef-MITNC-1.0`。这是源码可见协议，并非 OSI 认可的开源许可证。
此前按 MIT 发放的版本保留原有许可权利；历史标签、发行制品、第三方代码、
依赖许可证及上游数据条款保持不变。独立使用者使用工具的边界以协议第 2(c) 条为准。

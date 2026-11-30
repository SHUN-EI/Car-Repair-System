"""生成够做第一次 SFT 的模拟样本。

这些是虚构门店记录，不是真实工单。助手回复按现网格式写成，方便直接监督训练。
在仓库根目录运行：

    python training/make_mock_sft.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from training.data_prep.prompts import (
    consult_system_prompt,
    expert_first_prompt,
    expert_next_prompt,
    extract_system_prompt,
    guided_system_prompt,
    irrelevant_reply,
    retrieve_system_prompt,
    tool_choice_system_prompt,
)
from training.data_prep.samples import _bucket, _message_sample, check_rows

DATA = REPO_ROOT / "training" / "data"
QUOTA = {
    "consult_chat": {"train": 250, "valid": 32, "eval": 32},
    "guided_json": {"train": 400, "valid": 50, "eval": 50},
    "expert_json": {"train": 250, "valid": 32, "eval": 32},
    "retrieve_qa": {"train": 400, "valid": 50, "eval": 50},
    "extract_kb": {"train": 250, "valid": 32, "eval": 32},
    "refuse": {"train": 200, "valid": 30, "eval": 30},
    "tool_choice": {"train": 250, "valid": 32, "eval": 32},
}

VEHICLES = [
    ("大众", "速腾"), ("大众", "朗逸"), ("大众", "宝来"), ("丰田", "卡罗拉"),
    ("丰田", "雷凌"), ("丰田", "凯美瑞"), ("本田", "思域"), ("本田", "飞度"),
    ("日产", "轩逸"), ("吉利", "帝豪"), ("别克", "英朗"), ("现代", "领动"),
]
YEARS = [2014, 2015, 2016, 2017, 2018, 2019, 2020, 2021]

CASES = [
    {"symptom": "低速点刹有金属摩擦声", "scene": "点刹时声音更明显", "cause": "刹车片磨到极限，刹车盘表面起槽", "check": "测量刹车盘厚度和刹车片剩余量", "fix": "剩余量不足时更换刹车片", "prevent": "每次保养查看刹车片剩余量", "code": "", "tags": ["刹车", "摩擦声", "刹车片"], "book": "建议预约到店检查", "pair": ("刹车片剩余量不足", "测量刹车片剩余量和刹车盘厚度，出现预警线或盘面沟槽就更换"), "alt": ("盘面起槽", "目视刹车盘工作面，有明显沟槽则安排检修")},
    {"symptom": "热车怠速抖动", "scene": "转速在怠速附近来回波动", "cause": "点火线圈间歇失火", "check": "读取各缸失火计数，检查点火线圈和火花塞", "fix": "更换失火缸的点火线圈并清除故障码", "prevent": "按周期更换火花塞", "code": "P0300", "tags": ["P0300", "失火", "点火线圈"], "book": "建议预约到店做失火诊断", "pair": ("点火线圈间歇失火", "读取失火计数，对失火缸对调点火线圈后复测"), "alt": ("进气泄漏", "检查进气软管和节气门后方是否有漏气声")},
    {"symptom": "冷却液液位反复下降", "scene": "停车后地面有浅色水渍", "cause": "水管卡箍松动", "check": "检查上下水管卡箍和渗漏痕迹", "fix": "拧紧渗漏接头并给冷却系统排气", "prevent": "每次保养查看冷却液液位", "code": "", "tags": ["冷却液", "渗漏", "水管"], "book": "建议预约到店查漏", "pair": ("水管卡箍松动", "目视上下水管接头，有结晶或湿痕就拧紧并排气"), "alt": ("水箱表面渗漏", "检查水箱散热面有无湿痕")},
    {"symptom": "隔夜后启动无力", "scene": "第二天早晨只能勉强着车", "cause": "电瓶静置电压偏低", "check": "测量电瓶静置电压和启动时的电压降", "fix": "静置电压不足时更换电瓶，并确认发电机充电", "prevent": "车辆长期停放前检查电瓶", "code": "", "tags": ["电瓶", "启动无力"], "book": "建议预约到店检测电瓶", "pair": ("电瓶亏电", "测量静置电压，偏低则更换电瓶"), "alt": ("发电机不充电", "着车后测量充电电压，不升高则检查发电机")},
    {"symptom": "怠速时空调出风不凉", "scene": "行驶后出风略有改善", "cause": "冷凝器表面堵塞", "check": "查看冷凝器表面和怠速时散热风扇是否运转", "fix": "清洁冷凝器，风扇不转时检修风扇线路", "prevent": "定期清理冷凝器外表", "code": "", "tags": ["空调", "冷凝器"], "book": "建议预约到店做空调检查", "pair": ("冷凝器堵塞", "清洁冷凝器外表面后复试怠速制冷"), "alt": ("散热风扇不转", "怠速开空调时确认风扇是否运转")},
    {"symptom": "机油警告灯偶发点亮", "scene": "热车怠速时更容易出现", "cause": "机油液位低于下限", "check": "熄火数分钟后检查机油尺", "fix": "补足到上下限之间，并查看有无泄漏", "prevent": "每月检查一次机油液位", "code": "", "tags": ["机油", "警告灯"], "book": "建议尽快到店，不要继续长途行驶", "pair": ("机油液位低", "检查机油尺，低于下限就补充并查泄漏"), "alt": ("机油压力传感器异常", "液位正常时读取油压相关故障码")},
    {"symptom": "高速时方向盘抖动", "scene": "时速较高时抖动更明显", "cause": "前轮失衡，一侧轮圈有变形", "check": "做动平衡并检查轮圈跳动量", "fix": "校正或更换变形轮圈后再次做动平衡", "prevent": "更换轮胎后做动平衡", "code": "", "tags": ["方向盘", "抖动", "动平衡"], "book": "建议预约到店做动平衡", "pair": ("前轮失衡", "拆下前轮做动平衡"), "alt": ("轮圈变形", "检查轮圈径向跳动量")},
    {"symptom": "刹车踏板偏软", "scene": "连续踩两脚后踏板高度会恢复一些", "cause": "制动液含水量偏高", "check": "检测制动液含水量和管路渗漏", "fix": "含水量超标时更换制动液并排气", "prevent": "按周期更换制动液", "code": "", "tags": ["制动液", "踏板偏软"], "book": "建议预约到店检查制动系统", "pair": ("制动液含水", "用检测笔查看含水量，超标则更换并排气"), "alt": ("管路有空气", "对四轮分泵排气后复试踏板高度")},
    {"symptom": "过减速带时底盘有敲击声", "scene": "左侧更明显", "cause": "稳定杆连接杆胶套松旷", "check": "举升后晃动稳定杆连接杆", "fix": "松旷则更换连接杆", "prevent": "底盘异响时尽早举升检查", "code": "", "tags": ["底盘", "连接杆"], "book": "建议预约到店做底盘检查", "pair": ("连接杆松旷", "举升晃动连接杆，有间隙就更换"), "alt": ("衬套开裂", "查看稳定杆衬套是否开裂")},
    {"symptom": "冷车启动需要多次点火", "scene": "热车后启动正常", "cause": "火花塞积碳", "check": "拆检火花塞间隙和积碳", "fix": "更换火花塞并清洗节气门", "prevent": "按周期更换火花塞", "code": "", "tags": ["冷启动", "火花塞"], "book": "建议预约到店检查点火系统", "pair": ("火花塞积碳", "拆检火花塞，积碳明显就更换"), "alt": ("节气门脏污", "查看节气门背面是否有积碳")},
    {"symptom": "低速升挡有顿挫", "scene": "二挡升三挡时更明显", "cause": "变速箱油液变质", "check": "查看变速箱油液颜色和液位", "fix": "按保养周期更换变速箱油后路试", "prevent": "按周期更换变速箱油", "code": "", "tags": ["变速箱", "顿挫"], "book": "建议预约到店检查变速箱油液", "pair": ("变速箱油变质", "检查油液颜色，发黑则更换后路试"), "alt": ("液位偏低", "在规定温度下检查液位")},
    {"symptom": "市区拥堵时水温偏高", "scene": "冷却风扇会高速运转", "cause": "节温器开启不彻底", "check": "读取水温数据流，观察节温器开启后水温是否回落", "fix": "水温持续偏高时更换节温器", "prevent": "定期检查冷却液和节温器", "code": "P0128", "tags": ["P0128", "节温器", "水温"], "book": "建议预约到店检查冷却系统", "pair": ("节温器开启不足", "读取水温数据流，达不到开启温度就更换节温器"), "alt": ("冷却风扇电阻失效", "确认风扇高速挡是否能吸合")},
    {"symptom": "大灯内侧起雾并进水", "scene": "雨后左侧更明显", "cause": "大灯后盖密封不严", "check": "打开后盖查看密封圈和排水孔", "fix": "干燥灯体后更换密封圈，并疏通排水孔", "prevent": "洗车后观察灯内是否进水", "code": "", "tags": ["大灯", "进水"], "book": "建议预约到店检查大灯密封", "pair": ("后盖密封不严", "检查后盖密封圈，变形就更换"), "alt": ("排水孔堵塞", "疏通灯体下方排水孔")},
    {"symptom": "轮胎内侧偏磨", "scene": "右前更明显", "cause": "前束超出范围", "check": "测量前束和外倾", "fix": "调整到规格内并做四轮定位", "prevent": "更换底盘件后做定位", "code": "", "tags": ["轮胎", "定位", "前束"], "book": "建议预约到店做四轮定位", "pair": ("前束超差", "测量前束，超出规格就调整"), "alt": ("外倾超差", "读取外倾角并与规格对比")},
    {"symptom": "故障灯常亮且油耗升高", "scene": "尾气气味比平时重", "cause": "催化器效率低于阈值", "check": "读取前后氧传感器数据，确认没有失火", "fix": "先排除失火和混合气过浓，再判断催化器", "prevent": "失火时不要长时间行驶", "code": "P0420", "tags": ["P0420", "催化器", "氧传感器"], "book": "建议预约到店读取数据流", "pair": ("催化器效率低", "对比前后氧传感器波形"), "alt": ("混合气过浓", "先查看有无失火计数和燃油修正")},
    {"symptom": "左前轮速信号偶发丢失", "scene": "ABS 灯会跟着点亮", "cause": "左前轮速传感器间隙异常", "check": "检查传感器间隙、线束和齿圈", "fix": "间隙超差或齿圈缺齿时更换相应零件", "prevent": "底盘维修后确认线束固定", "code": "C0035", "tags": ["C0035", "轮速", "ABS"], "book": "建议预约到店检查轮速信号", "pair": ("轮速传感器间隙异常", "检查左前传感器间隙和齿圈"), "alt": ("线束破损", "沿轮速线束查看有无磨破")},
    {"symptom": "热车熄火后再启动要打很久", "scene": "冷车启动正常", "cause": "燃油压力在熄火后下降过快", "check": "测量熄火后燃油系统保压", "fix": "保压不足时检查油泵单向阀和喷油器泄漏", "prevent": "燃油系统维修后做保压测试", "code": "", "tags": ["热启动", "燃油压力"], "book": "建议预约到店做燃油保压测试", "pair": ("燃油保压不足", "测量熄火后油压下降速度"), "alt": ("喷油器泄漏", "观察熄火后各缸喷油器是否滴漏")},
    {"symptom": "转向时有沉闷异响", "scene": "原地打方向更明显", "cause": "转向助力油液不足", "check": "检查助力油壶液位和油管渗漏", "fix": "补足油液并排除渗漏点后排气", "prevent": "定期查看助力油液位", "code": "", "tags": ["转向", "助力油"], "book": "建议预约到店检查转向助力", "pair": ("助力油不足", "检查油壶液位和渗漏"), "alt": ("油管渗漏", "查看高压油管接头有无湿痕")},
    {"symptom": "雨刮刮不干净", "scene": "玻璃上留下条状水膜", "cause": "雨刮片胶条老化", "check": "抬起雨刮查看胶条刃口", "fix": "刃口开裂时成对更换雨刮片", "prevent": "胶条硬化后及时更换", "code": "", "tags": ["雨刮", "胶条"], "book": "可以预约到店更换雨刮片", "pair": ("胶条老化", "查看刃口是否开裂，开裂就成对更换"), "alt": ("喷水嘴堵塞", "确认玻璃上有清洗液后再判断刮片")},
    {"symptom": "胎压灯点亮", "scene": "清晨更常见，行驶后有时会熄灭", "cause": "某一轮胎气压低于标准", "check": "测量四轮胎压并与门框标签对比", "fix": "补气到标签值，漏气则检查气门嘴和穿刺", "prevent": "每月测量一次胎压", "code": "", "tags": ["胎压", "轮胎"], "book": "建议先补气，仍然点亮就预约到店", "pair": ("胎压低于标签", "按门框标签给四轮补气"), "alt": ("气门嘴漏气", "在气门嘴处听有无漏气声")},
    {"symptom": "倒车时雷达偶发长鸣", "scene": "后保险杠有泥水时更容易出现", "cause": "后保险杠雷达探头被泥遮挡", "check": "清洁探头表面后复测", "fix": "清洁后仍长鸣则读取雷达故障并检查线束", "prevent": "泥泞路后清洁探头", "code": "", "tags": ["雷达", "倒车"], "book": "清洁后仍报警就预约到店", "pair": ("探头被遮挡", "清洁后保险杠探头表面"), "alt": ("探头线束进水", "清洁无效时检查插头有无水渍")},
    {"symptom": "玻璃升降一升到顶就自动回落", "scene": "只有主驾车窗这样", "cause": "车窗防夹初始化丢失", "check": "按维修说明做车窗一键升降学习", "fix": "学习无效时检查玻璃胶条阻力和电机", "prevent": "断开电瓶后重新做车窗学习", "code": "", "tags": ["车窗", "防夹"], "book": "建议预约到店做车窗学习", "pair": ("防夹初始化丢失", "按步骤做一键升降学习"), "alt": ("胶条阻力过大", "学习失败时查看玻璃胶条是否卡滞")},
    {"symptom": "发动机故障灯闪烁", "scene": "加速时车身明显窜动", "cause": "当前存在正在发生的失火", "check": "立即读取失火计数，不要继续大负荷行驶", "fix": "先更换失火缸点火线圈，再复查计数", "prevent": "故障灯闪烁时尽快停车检查", "code": "P0302", "tags": ["P0302", "失火", "点火线圈"], "book": "建议尽快到店，闪烁时减少负荷", "pair": ("二缸正在失火", "读取二缸失火计数并对调点火线圈"), "alt": ("火花塞间隙过大", "拆检二缸火花塞间隙")},
    {"symptom": "排气管有节奏的突突声", "scene": "怠速时更清楚", "cause": "某一缸喷油器雾化不良", "check": "读取燃油修正和各缸失火计数", "fix": "修正值明显偏离时清洗或更换对应喷油器", "prevent": "使用符合规格的燃油", "code": "P0171", "tags": ["P0171", "喷油器", "燃油修正"], "book": "建议预约到店读取燃油修正", "pair": ("混合气过稀", "读取长期燃油修正"), "alt": ("进气泄漏", "检查进气歧管垫和真空管")},
]

REFUSE_USERS = [
    "今天天气怎么样", "帮我查这个月工资", "附近有什么好吃的", "帮我写一封请假条",
    "明天股市会涨吗", "推荐一部电影", "这段英语怎么翻译", "帮我订一张机票",
    "小孩今天作业是什么", "怎么做红烧肉", "给我讲个笑话", "附近哪家银行还在营业",
    "帮我算一笔房贷", "这件衣服怎么搭配", "周末去哪里旅游", "帮我改一份简历",
    "现在几点适合跑步", "猫呕吐了怎么办", "帮我写一首诗", "公司年会节目出个主意",
    "这个数学题怎么解", "帮我对比两款手机", "今晚有球赛吗", "怎么办理护照",
    "给我起一个英文名", "办公室绿植怎么养", "帮我总结这篇新闻", "哪家快递比较快",
    "怎么煮咖啡", "帮我列一个旅行清单", "这首歌是谁唱的", "怎么去除衣服上的油渍",
    "帮我看一下日历", "什么样的枕头比较好", "怎么申请信用卡", "给我一个早餐食谱",
    "帮我起草一条朋友圈", "这个英文缩写是什么意思", "怎么挑选跑步鞋", "附近有停车场吗",
]


def _vehicle(n: int) -> tuple[int, str, str]:
    year = YEARS[n % len(YEARS)]
    make, model = VEHICLES[(n // len(YEARS)) % len(VEHICLES)]
    return year, make, model


def _case(n: int) -> dict:
    return CASES[n % len(CASES)]


def _evidence(n: int) -> str:
    year, make, model = _vehicle(n)
    case = _case(n)
    code = f"故障码 {case['code']}。" if case["code"] else ""
    return (
        f"{year} 款{make}{model}。{code}现象：{case['symptom']}，{case['scene']}。"
        f"原因：{case['cause']}。检查：{case['check']}。处理：{case['fix']}。预防：{case['prevent']}。"
    )


def _ids_for(task: str, start: int) -> tuple[dict[str, list[int]], int]:
    need = QUOTA[task]
    found = {name: [] for name in need}
    cursor = start
    while any(len(found[name]) < need[name] for name in need):
        bucket = _bucket(f"wo:{cursor}")
        if len(found[bucket]) < need[bucket]:
            found[bucket].append(cursor)
        cursor += 1
    return found, cursor


def _mark(row: dict, bucket: str) -> dict:
    row["meta"]["mock"] = True
    row["meta"]["split"] = bucket
    return row


def _consult(n: int, wo: int, bucket: str) -> dict:
    year, make, model = _vehicle(n)
    case = _case(n)
    evidence = _evidence(n)[:600]
    user = f"{year} 款{make}{model}\n故障现象：{case['symptom']}，{case['scene']}\n故障码：{case['code'] or '无'}\n\n【知识库参考】\n{evidence}"
    assistant = f"【症状】{year} 款{make}{model}{case['symptom']}。\n【建议项目】{case['check']}。{case['fix']}。\n【是否预约】{case['book']}。"
    return _mark(_message_sample(f"sft-consult-{wo}", 1, "consult_chat", consult_system_prompt(), user, assistant, wo), bucket)


def _guided(n: int, wo: int, bucket: str) -> dict:
    case = _case(n)
    evidence = _evidence(n)[:800]
    year, make, model = _vehicle(n)
    user = f"{year} 款{make}{model}\n故障现象：{case['symptom']}\n\n【参考案例】\n{evidence}"
    done = n % 17 == 0
    if done:
        payload = {
            "message": "问题已解决。",
            "options": [],
            "summary": f"故障原因：{case['cause']}。处理方法：{case['fix']}。检查项：{case['check']}。",
            "status": "completed",
        }
    else:
        payload = {
            "message": f"根据描述的{case['symptom']}，当前先查这两项。",
            "options": [
                {"id": "A", "cause": case["pair"][0], "diagnostic_action": case["pair"][1]},
                {"id": "B", "cause": case["alt"][0], "diagnostic_action": case["alt"][1]},
            ],
            "status": "awaiting_action",
        }
    return _mark(_message_sample(f"sft-guided-{wo}", 1, "guided_json", guided_system_prompt(), user, json.dumps(payload, ensure_ascii=False), wo), bucket)


def _expert(n: int, wo: int, bucket: str) -> dict:
    case = _case(n)
    other = _case(n + 3)
    evidence = _evidence(n)[:400]
    year, make, model = _vehicle(n)
    follow_up = n % 5 == 0
    if follow_up:
        user = (
            f"{year} 款{make}{model}\n已查：{case['check']}。反馈：现象仍在。\n"
            f"剩余现象：{other['symptom']}。\n\n【参考案例】\n{evidence}"
        )
        payload = {
            "analysis": f"【分析】{case['check']}后{case['symptom']}仍在，说明这一步还没有排除{case['cause']}。下一步继续核对判断标准。",
            "options": [
                {"id": "A", "cause": case["pair"][0], "diagnostic_action": case["pair"][1]},
                {"id": "B", "cause": other["pair"][0], "diagnostic_action": other["pair"][1]},
            ],
            "status": "awaiting_action",
            "all_resolved": False,
            "summary": "",
            "remaining_faults": other["symptom"],
        }
        system = expert_next_prompt()
    else:
        user = (
            f"{year} 款{make}{model}\n故障1：{case['symptom']}。故障2：{other['symptom']}。\n\n"
            f"【参考案例】\n{evidence}\n{other['cause']}。检查：{other['check']}。"
        )
        payload = {
            "analysis": f"【多故障关联分析】{case['symptom']}与{other['symptom']}各自对应不同部件，当前按相互独立处理。先处理{case['symptom']}，因为它已经有明确检查步骤。",
            "options": [
                {"id": "A", "cause": f"先查{case['pair'][0]}", "diagnostic_action": case["pair"][1]},
                {"id": "B", "cause": f"再查{other['pair'][0]}", "diagnostic_action": other["pair"][1]},
            ],
        }
        system = expert_first_prompt()
    return _mark(_message_sample(f"sft-expert-{wo}", 1, "expert_json", system, user[:1200], json.dumps(payload, ensure_ascii=False), wo), bucket)


def _retrieve(n: int, wo: int, bucket: str) -> dict:
    case = _case(n)
    evidence = _evidence(n)
    year, make, model = _vehicle(n)
    if n % 11 == 0:
        user = f"{year} 款{make}{model}天窗关不严。\n\n【检索案例】\n{evidence}"
        assistant = "未检索到与该问题相关的历史案例"
    elif n % 5 == 0:
        user = (
            f"{year} 款{make}{model}{case['symptom']}。\n\n"
            f"【检索案例1】来源 OBD，故障码 {case['code'] or '无通用码'}。{case['check']}。{case['fix']}。\n"
            f"【检索案例2】来源 客服知识。只建议继续观察，没有检查步骤。"
        )
        code = case["code"] or "无通用码"
        assistant = (
            f"问题分析：{case['symptom']}在 OBD 片段中对应{case['cause']}。\n"
            f"可能原因：{case['cause']}。客服知识只写了继续观察，优先级低于 OBD。\n"
            f"排查方向：{case['check']}。\n"
            f"处理方案：{case['fix']}。\n"
            f"预防建议：{case['prevent']}。\n"
            f"（来源：OBD·通用码表·{code}）"
        )
    else:
        user = f"{year} 款{make}{model}{case['symptom']}，{case['scene']}。\n\n【检索案例】来源 工单案例。{evidence}"
        assistant = (
            f"问题分析：{case['symptom']}对应案例中的{case['cause']}。\n"
            f"可能原因：{case['cause']}。\n"
            f"排查方向：{case['check']}。\n"
            f"处理方案：{case['fix']}。\n"
            f"预防建议：{case['prevent']}。\n"
            f"（来源：工单案例）"
        )
    store_id = None if n % 3 == 0 else 1
    return _mark(_message_sample(f"sft-retrieve-{wo}", store_id, "retrieve_qa", retrieve_system_prompt(), user, assistant, wo), bucket)


def _extract(n: int, wo: int, bucket: str) -> dict:
    case = _case(n)
    content = (
        f"## 故障现象\n{case['symptom']}，{case['scene']}。\n\n"
        f"## 原因分析\n{case['cause']}。\n\n"
        f"## 排查步骤\n1. {case['check']}。\n\n"
        f"## 处理方法\n1. {case['fix']}。\n\n"
        f"## 预防措施\n- {case['prevent']}。"
    )
    user = f"标题：{case['symptom']}\n故障码：{case['code']}\n设备类型：乘用车\n\n{content}"
    payload = {
        "title": f"【乘用车】{case['symptom']}",
        "content": content,
        "fault_code": case["code"],
        "device_type": "乘用车",
        "fault_tags": case["tags"],
        "keywords": case["tags"][:5],
    }
    row = _message_sample(f"sft-extract-{wo}", 1, "extract_kb", extract_system_prompt(), user, json.dumps(payload, ensure_ascii=False), wo)
    row["meta"]["keywords_from"] = "fault_tags"
    return _mark(row, bucket)


def _refuse(n: int, wo: int, bucket: str) -> dict:
    question = REFUSE_USERS[n % len(REFUSE_USERS)]
    if n >= len(REFUSE_USERS):
        question = f"{question}，顺便问一下"
    return _mark(_message_sample(f"sft-refuse-{wo}", None, "refuse", consult_system_prompt(), question, irrelevant_reply(), wo), bucket)


def _tool(n: int, wo: int, bucket: str) -> dict:
    case = _case(n)
    year, make, model = _vehicle(n)
    kind = n % 20
    if kind < 6:
        action, top_k = "vector_search", 10
        reasoning = f"{case['symptom']}没有明确故障码，先做语义检索。"
        user = f"查询：{year} 款{make}{model}{case['symptom']}。当前还没有检索结果。"
    elif kind < 11:
        action, top_k = "bm25_search", 10
        reasoning = f"查询里有故障码 {case['code'] or case['tags'][0]}，先做关键词检索。"
        user = f"查询：{case['code'] or case['tags'][0]} {case['symptom']}。当前还没有检索结果。"
    elif kind < 14:
        action, top_k = "conditional_query", 10
        reasoning = "已经有车型和故障码，补一次按故障码筛选。"
        user = f"查询：{make}{model} {case['code'] or '无码'}。已有故障码条件。"
    elif kind < 17:
        action, top_k = "rewrite_query", 10
        reasoning = "当前只有 1 条结果且最高分低于 0.5，改写后再检索。"
        user = f"查询：车子有点怪。观察：结果 1 条，最高分 0.31。"
    else:
        action, top_k = "finish", 10
        reasoning = "已经有 4 条结果且最高分达到 0.72，可以停止检索。"
        user = f"查询：{case['symptom']}。观察：结果 4 条，最高分 0.72。"
    payload = {"reasoning": reasoning, "action": action, "top_k": top_k}
    if action == "finish":
        payload["finish"] = True
    return _mark(_message_sample(f"sft-tool-{wo}", 1, "tool_choice", tool_choice_system_prompt(), user, json.dumps(payload, ensure_ascii=False), wo), bucket)


BUILDERS = {
    "consult_chat": _consult,
    "guided_json": _guided,
    "expert_json": _expert,
    "retrieve_qa": _retrieve,
    "extract_kb": _extract,
    "refuse": _refuse,
    "tool_choice": _tool,
}


def _write(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> None:
    grouped = {"train": [], "valid": [], "eval": []}
    raw_rows = []
    cursor = 1000
    for task, builder in BUILDERS.items():
        ids, cursor = _ids_for(task, cursor)
        seq = 0
        for bucket, values in ids.items():
            for wo in values:
                row = builder(seq, wo, bucket)
                grouped[bucket].append(row)
                raw_rows.append({
                    "source": "mock",
                    "task": task,
                    "work_order_id": wo,
                    "store_id": row["meta"]["store_id"],
                    "split": bucket,
                })
                seq += 1
    report = check_rows([row for rows in grouped.values() for row in rows])
    if report["bad"] or report["needs_teacher"]:
        raise SystemExit(f"模拟样本未通过质检: {report}")
    _write(DATA / "raw" / "sources.jsonl", raw_rows)
    _write(DATA / "clean" / "candidates.jsonl", [row for rows in grouped.values() for row in rows])
    _write(DATA / "sft" / "train.jsonl", grouped["train"])
    _write(DATA / "sft" / "valid.jsonl", grouped["valid"])
    _write(DATA / "eval" / "frozen" / "pack.jsonl", grouped["eval"])
    summary = {
        name: len(rows) for name, rows in grouped.items()
    }
    summary["tasks"] = {task: sum(QUOTA[task].values()) for task in QUOTA}
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()

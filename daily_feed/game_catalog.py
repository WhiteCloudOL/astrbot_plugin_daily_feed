"""Optional game filters and verified editorial sections for specific titles."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Game:
    sky: str = ""
    channel: str = ""
    aliases: tuple[str, ...] = ()


GAME_GROUPS = {
    "新作与前瞻": {
        "白银之城": Game("silver-palace"),
        "星布谷地": Game("xbgd"),
        "蓝色星原：旅谣": Game("azur-promilia", aliases=("蓝色星原",)),
        "明日方舟：终末地": Game("arknights-endfield", "mrfzzmd", aliases=("终末地",)),
        "异环": Game("neverness-to-everness"),
        "无限大": Game("wuxianda", aliases=("代号无限大",)),
        "归环": Game("rewinding-cadence"),
        "望月": Game("wang-yue-shou-you"),
        "崩坏：因缘精灵": Game("honkai-nexus-anima", aliases=("因缘精灵",)),
        "异人之下": Game("yirenzhixia"),
        "洛克王国：世界": Game("rock-kingdom-world", aliases=("洛克王国世界",)),
        "二重螺旋": Game("er-chong-luo-xuan-shou-you"),
        "卡厄思梦境": Game("kesmj", aliases=("卡厄思",)),
        "伍六七：暗影交锋": Game(aliases=("暗影交锋",)),
        "少女前线：蓝蝶契约": Game(aliases=("蓝蝶契约",)),
        "未眠野": Game(),
        "不完全燃烧": Game(),
        "无限速": Game(),
    },
    "开放世界与动作": {
        "原神": Game("yuanshen", "ys"),
        "绝区零": Game("zonezero", "juequling"),
        "鸣潮": Game("wutheringwaves", "mingchao"),
        "崩坏3": Game("beng-huai-3-p", aliases=("崩坏三",)),
        "战双帕弥什": Game(aliases=("战双",)),
        "尘白禁区": Game("cbjq"),
        "幻塔": Game("towerfantasy"),
        "星痕共鸣": Game("star-resonance"),
    },
    "策略与角色扮演": {
        "崩坏：星穹铁道": Game(
            "hkstarrail",
            "xqtd",
            aliases=(
                "星穹铁道",
                "崩铁",
                "星铁",
            ),
        ),
        "明日方舟": Game("arknights", "arknights"),
        "碧蓝航线": Game("azur-lane-p"),
        "蔚蓝档案": Game("blue-archive", aliases=("碧蓝档案",)),
        "重返未来：1999": Game("reverse-1999", aliases=("重返未来",)),
        "胜利女神：新的希望": Game(
            "gov-nikke",
            aliases=(
                "胜利女神",
                "妮姬",
                "NIKKE",
            ),
        ),
        "少女前线2：追放": Game(
            aliases=(
                "少女前线2",
                "少前2",
            )
        ),
        "命运-冠位指定": Game(
            aliases=(
                "FGO",
                "命运冠位指定",
            )
        ),
        "无期迷途": Game(),
        "深空之眼": Game(),
        "棕色尘埃2": Game("brown-dust2", aliases=("棕色尘埃",)),
        "阴阳师": Game("onmyoji-mobile"),
        "伊瑟": Game("etheria-restart"),
        "炽焰天穹": Game("chi-yan-tian-qiong-shou-you", aliases=("绯染天空",)),
        "白荆回廊": Game("baijinhuilang"),
        "赛马娘": Game("umamusume-pretty-derby", aliases=("闪耀优俊少女",)),
        "少女前线：云图计划": Game("neuralcloud", aliases=("云图计划",)),
        "异象回声": Game("yxhs"),
        "女神异闻录：夜幕魅影": Game(
            aliases=(
                "夜幕魅影",
                "P5X",
            )
        ),
        "公主连结": Game(aliases=("公主连接",)),
        "物华弥新": Game(),
        "交错战线": Game(),
        "新月同行": Game(),
        "银与绯": Game(),
        "第七史诗": Game(),
        "影之诗：超凡世界": Game(aliases=("影之诗",)),
        "杖剑传说": Game(),
    },
    "剧情、换装与音乐": {
        "恋与深空": Game(),
        "无限暖暖": Game("wxnn"),
        "闪耀暖暖": Game("shining-nikki"),
        "以闪亮之名": Game("life-makeover"),
        "如鸢": Game("daihaoyuan", aliases=("代号鸢",)),
        "光与夜之恋": Game(),
        "未定事件簿": Game(),
        "世界之外": Game(),
        "恋与制作人": Game(),
        "时空中的绘旅人": Game(aliases=("绘旅人",)),
        "初音未来：缤纷舞台": Game(
            aliases=(
                "缤纷舞台",
                "世界计划",
            )
        ),
    },
}
GAMES = {title: game for group in GAME_GROUPS.values() for title, game in group.items()}

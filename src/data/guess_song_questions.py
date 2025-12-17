from dataclasses import dataclass
from typing import List

@dataclass
class Question:
    id: str
    image_path: str         # 題目圖片檔路徑
    answers: List[str]      # 可接受答案（多寫法）
    hint: str               # 提示詞（例如：歌手名、關鍵字）
    time_limit: float = 30  # 總作答秒數
    hint_time: float = 15   # 幾秒後顯示提示


QUESTION_BANK: List[Question] = [
    Question(
        id="song_001",
        image_path="assets/images/quiz/q001.jpg",
        answers=["我最親愛的", "我最亲爱的"],
        hint="五個字 / 張惠妹",
    ),
    Question(
        id="song_002",
        image_path="assets/images/quiz/q002.jpg",
        answers=["你是我的花朵"],
        hint="六個字 / 五月天？不是，是「運動會歌」",
    ),
    Question(
        id="song_003",
        image_path="assets/images/quiz/q003.jpg",
        answers=["失語者"],
        hint="三個字 / 蔡健雅",
    ),
    Question(
        id="song_004",
        image_path="assets/images/quiz/q004.jpg",
        answers=["太想愛你"],
        hint="四個字 / 張信哲",
    ),
    Question(
        id="song_005",
        image_path="assets/images/quiz/q005.jpg",
        answers=["橘子汽水"],
        hint="四個字 / 南拳媽媽",
    ),
    Question(
        id="song_006",
        image_path="assets/images/quiz/q006.jpg",
        answers=["自娛自樂"],
        hint="四個字 / 金志文",
    ),
    Question(
        id="song_007",
        image_path="assets/images/quiz/q007.jpg",
        answers=["小太陽"],
        hint="三個字 / 五月天",
    ),
    Question(
        id="song_008",
        image_path="assets/images/quiz/q008.jpg",
        answers=["紅豆"],
        hint="兩個字 / 王菲",
    ),
    Question(
        id="song_009",
        image_path="assets/images/quiz/q009.jpg",
        answers=["內疚"],
        hint="兩個字 / 陳奕迅",
    ),
    Question(
        id="song_010",
        image_path="assets/images/quiz/q010.jpg",
        answers=["一笑傾城"],
        hint="四個字 / 汪蘇瀧",
    ),
    Question(
        id="song_011",
        image_path="assets/images/quiz/q011.jpg",
        answers=["眼淚"],
        hint="兩個字 / 范曉萱",
    ),
    Question(
        id="song_012",
        image_path="assets/images/quiz/q012.jpg",
        answers=["愛我的時候"],
        hint="五個字 / 周興哲 / 單依純",
    ),
    Question(
        id="song_013",
        image_path="assets/images/quiz/q013.jpg",
        answers=["趁早"],
        hint="兩個字 / 張宇",
    ),
    Question(
        id="song_014",
        image_path="assets/images/quiz/q014.jpg",
        answers=["傳奇"],
        hint="兩個字 / 周華健（王菲翻唱更紅）",
    ),
    Question(
        id="song_015",
        image_path="assets/images/quiz/q015.jpg",
        answers=["童話"],
        hint="兩個字 / 光良",
    ),
    Question(
        id="song_016",
        image_path="assets/images/quiz/q016.jpg",
        answers=["不介意"],
        hint="三個字 / 鶴TheCrane",
    ),
    Question(
        id="song_017",
        image_path="assets/images/quiz/q017.jpg",
        answers=["謝幕"],
        hint="兩個字 / 林俊傑",
    ),
]

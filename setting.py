# --- ゲーム全体の基本設定 -------------------------
"""画面設定"""
WIDTH = 800     # 画面の幅
HEIGHT = 600    # 画面の高さ
FPS = 60        # フレームレート

"""色の定義"""
BG_COLOR = (40, 40, 40)             # 背景色
BALL_COLOR = (255, 120, 120)        # ボールの色
RACKET_COLOR = (255, 0, 0)          # ラケットの色
BLOCK_COLORS = [(0, 150, 255)]      # ブロックの色
SPEEDUP_BLOCK_COLOR = (255, 100, 0) # スピードアップブロックの色


"""ゲームオブジェクトのパラメータ"""
BALL_RADIUS = 15                    # ボール半径
BALL_INITIAL_V = (5, 5)             # ボールの初速
RACKET_W = 130                      # ラケットの幅
RACKET_H = 10                       # ラケットの高さ
RACKET_SPEED = 15                   # ラケットの移動速度
BLOCK_W = (WIDTH - 100) // 10       # ブロックの幅 (画面幅に合わせて調整)
BLOCK_H = 25                        # ブロックの高さ
BLOCK_ROWS = 6                      # ブロックの行数
BLOCK_COLS = 9                      # ブロックの列数
BLOCK_GAP = 5                       # ブロック間の隙間
BLOCK_TOP_OFFSET = 90               # ブロックの画面上部からのオフセット
BLOCK_START_X = 75                  # ブロック群の開始X座標
BALL_SPEED_UP_FACTOR = 1.1          # スピードの増加率 (1.1倍 = 10%アップ)
BALL_SPEED_MAX = 5                  # ボールの最大速度
LIFE_MAX = 5                        # 最大ライフ数

"""ジョイスティック設定"""
JOYSTICK_DEADZONE = 100     # ジョイスティックの遊び(中心と判定する範囲)
FIRST_JOY_X = 512           # ジョイスティックの初期X座標 (中央位置)

"""シリアル通信のプロトコル定義"""
PORT = 'COM3'                 # 使用するArduinoのポートに合わせて変更
BAUDRATE = 9600
TIMEOUT = 1.0                 # タイムアウト

"""Arduinoへ送信するコマンド"""
STATE_REQUEST = bytes([0xA1]) # 状態要求 (Python -> Arduino)
LIFE_UPDATE = bytes([0xB0])   # ライフ更新通知 (Python -> Arduino)

"""Arduinoから受信する応答"""
ACK = bytes([0x06])           # 成功応答
NACK = bytes([0x15])          # 失敗応答
"""通信タイミング"""
REQ_INTERVAL_time = 0.05       # 状態要求を送信する間隔（秒）
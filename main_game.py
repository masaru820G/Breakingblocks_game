# --- ライブラリの読み込み -------------------------
import pygame
import sys
import time
import serial
import random
import setting as s    # ゲームの各情報をまとめたsetting.py ファイルを s という名前でインポート

# --- シリアルポートの初期化 -----------------------
ser = None
try:
    ser = serial.Serial(s.PORT, s.BAUDRATE, timeout=s.TIMEOUT)
    print(f"ポート {s.PORT} に接続しました。")
except serial.SerialException as e:
    print(f"Serialport error: {e}")
    print(f"コントローラが接続されているか、ポート'{s.PORT}'が正しいか確認してください。")
except Exception as e:
    print(f"予期せぬエラーが発生しました: {e}")

# --- 通信関数 -------------------------------------
def request_controller_state():
    if not ser or not ser.is_open: return "ERROR"
    for _ in range(3):
        try:
            ser.reset_input_buffer()
            ser.write(s.STATE_REQUEST)
            response = ser.read(6)
            if len(response) == 6:
                joy_str = response[:4].decode('ascii')
                if joy_str.isdigit():
                    joy_val = int(joy_str)
                    start_btn = response[4]
                    pause_btn = response[5]
                    return joy_val, start_btn, pause_btn
                else: print(f"通信エラー: 不正なジョイスティック値を受信 {response}")
            else: print(f"通信エラー: 応答長が不足 {len(response)} bytes")
        except Exception as e: print(f"request_controller_stateで例外発生: {e}")
        time.sleep(0.05)
    print("通信エラー: 3回試行しましたが、応答を取得できませんでした。")
    return "ERROR"

def send_life_to_controller(life):
    if not ser or not ser.is_open: return False
    message = s.LIFE_UPDATE + bytes([life])
    for _ in range(3):
        try:
            ser.write(message)
            resp = ser.read(1)
            if resp == s.ACK:
                print(f"ライフ数({life})送信成功 (ACK受信)")
                return True
            elif resp == s.NACK: print("通信エラー: NACKを受信しました。リトライします。")
            elif not resp: print(f"通信エラー: タイムアウト。")
            else: print(f"通信エラー: 不明な応答({resp})を受信しました。")
        except Exception as e: print(f"send_life_to_controllerで例外発生: {e}")
        time.sleep(0.05)
    print("通信エラー: ライフ更新に3回失敗しました。")
    return False

# --- メインゲーム関数 -------------------------------
def main():
    pygame.init()
    # 画面の初期化とフォントの設定
    screen = pygame.display.set_mode((s.WIDTH, s.HEIGHT))
    pygame.display.set_caption("Breaking blocks")
    clock = pygame.time.Clock()
    font_large = pygame.font.SysFont("Meiryo", 70)
    font_small = pygame.font.SysFont("Meiryo", 20)
    font_status = pygame.font.SysFont("Meiryo", 20)
    # ゲームの初期状態変数
    game_state = "READY"  # READY, PLAYING, PAUSED, GAMEOVER, CLEAR
    communication_error = False
    life = s.LIFE_MAX
    score = 0
    first_joy_x = s.FIRST_JOY_X           # ジョイスティックの初期X座標 (中央位置)
    # ボールの初期位置と速度
    ball = pygame.Rect(s.WIDTH // 2 - s.BALL_RADIUS, s.HEIGHT // 2, s.BALL_RADIUS * 2, s.BALL_RADIUS * 2)
    ball_dx, ball_dy = 0, 0
    racket = pygame.Rect((s.WIDTH - s.RACKET_W) // 2, s.HEIGHT - 30, s.RACKET_W, s.RACKET_H)
    # ブロックリストとリセット用関数
    blocks = []
    def reset_blocks():
        blocks.clear()
        for i in range(s.BLOCK_ROWS):
            for j in range(s.BLOCK_COLS):
                bx = s.BLOCK_START_X + j * (s.BLOCK_W + s.BLOCK_GAP)
                by = s.BLOCK_TOP_OFFSET + i * (s.BLOCK_H + s.BLOCK_GAP)
                # 10%の確率でスピードアップブロックを生成
                if random.random() < 0.1:
                    block_type = 'speed_up'
                    color = s.SPEEDUP_BLOCK_COLOR # スピードアップブロックの色
                else:
                    block_type = 'normal'
                    color = s.BLOCK_COLORS[i % len(s.BLOCK_COLORS)] # 通常のブロックの色
                blocks.append({
                    'rect': pygame.Rect(bx, by, s.BLOCK_W, s.BLOCK_H),
                    'color': color,
                    'type': block_type
                })
    reset_blocks()
    # 通信・入力関連の変数
    start_btn, pause_btn = 0, 0
    last_request_time = 0
    # 初期ライフをArduinoに送信
    if ser and not send_life_to_controller(life):
        communication_error = True
    
    # --- メインループ ---------------------------------
    while True:
        """1. イベント処理と通信による入力受付"""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                if ser and ser.is_open:
                    ser.close()
                pygame.quit()
                sys.exit()
        now = time.time()
        if not communication_error and now - last_request_time > s.REQ_INTERVAL_time:
            state_data = request_controller_state()
            last_request_time = now
            if state_data == "ERROR":
                communication_error = True
            else:
                first_joy_x, start_btn, pause_btn = state_data
                
        """2. ゲーム状態ごとのロジック更新"""
        # ---【PLAYING】状態の処理 ---
        if game_state == "PLAYING":
            if pause_btn == ord('1'):
                game_state = "PAUSED"
                time.sleep(0.2)
            # ジョイスティックの傾きがデッドゾーンを超えたら、一定速度でラケットを動かす
            if first_joy_x > 512 + s.JOYSTICK_DEADZONE:
                racket.x += s.RACKET_SPEED
            elif first_joy_x < 512 - s.JOYSTICK_DEADZONE:
                racket.x -= s.RACKET_SPEED
            # 画面外に出ないように座標を制限
            racket.x = max(0, min(s.WIDTH - s.RACKET_W, racket.x))
            # ボール移動と衝突判定
            ball.x += ball_dx
            ball.y += ball_dy
            # 壁との衝突判定（左右）
            if ball.left <= 0:
                ball.left = 0      # 位置を画面内に補正
                ball_dx *= -1
            elif ball.right >= s.WIDTH:
                ball.right = s.WIDTH # 位置を画面内に補正
                ball_dx *= -1
            # 壁との衝突判定（上）
            if ball.top <= 0:
                ball.top = 0       # 位置を画面内に補正
                ball_dy *= -1
            # ラケットとの衝突判定
            if ball.colliderect(racket) and ball_dy > 0:
                ball.bottom = racket.top
                ball_dy *= -1
            # ブロックとの衝突
            for block in blocks[:]:
                if ball.colliderect(block['rect']):
                    # 壊したブロックがスピードアップブロックかチェック
                    if block['type'] == 'speed_up':
                        # 速度が上限未満の場合のみスピードアップ
                        if abs(ball_dx) < s.BALL_SPEED_MAX and abs(ball_dy) < s.BALL_SPEED_MAX:
                            ball_dx *= s.BALL_SPEED_UP_FACTOR
                            ball_dy *= s.BALL_SPEED_UP_FACTOR
                            print("スピードアップ") # 確認用メッセージ
                    blocks.remove(block)
                    ball_dy *= -1
                    score += 10
                    break
            # ミスした時の処理
            if ball.top > s.HEIGHT:
                life -= 1
                if not send_life_to_controller(max(life, 0)): communication_error = True
                if life <= 0:
                    game_state = "GAME_OVER"
                else:
                    game_state = "READY"
                ball_dx, ball_dy = 0, 0
            # クリア判定
            if not blocks:
                game_state = "CLEAR"
                ball_dx, ball_dy = 0, 0
        # ---【READY】状態の処理 ---
        elif game_state == "READY":
            ball.center = (racket.centerx, racket.top - s.BALL_RADIUS)
            if start_btn == ord('1'):
                game_state = "PLAYING"
                ball_dx = random.choice([-1, 1]) * s.BALL_INITIAL_V[0]
                ball_dy = s.BALL_INITIAL_V[1]
                time.sleep(0.2)
        # ---【PAUSED】状態の処理 ---
        elif game_state == "PAUSED":
            if pause_btn == ord('1'):
                game_state = "PLAYING"
                time.sleep(0.2)
        # ---【GAME OVER / CLEAR】状態の処理 ---
        elif game_state == "GAME_OVER" or game_state == "CLEAR":
            if start_btn == ord('1'):
                life = s.LIFE_MAX
                score = 0
                reset_blocks()
                if not send_life_to_controller(life): communication_error = True
                game_state = "READY"
                time.sleep(0.2)
                
        """3. 描画処理"""
        screen.fill(s.BG_COLOR)
        pygame.draw.circle(screen, s.BALL_COLOR, ball.center, s.BALL_RADIUS)
        pygame.draw.rect(screen, s.RACKET_COLOR, racket)
        for block in blocks:
            pygame.draw.rect(screen, block['color'], block['rect'])
        # ライフとスコアの表示
        status_text = f"LIFE: {life}  SCORE: {score}"
        txt_surf = font_status.render(status_text, True, (240, 240, 240))
        screen.blit(txt_surf, (10, 10))
        # ゲーム状態に応じたメッセージ表示
        if communication_error:
            msg_surf = font_large.render("通信エラー", True, (255, 0, 0))
            screen.blit(msg_surf, msg_surf.get_rect(center=(s.WIDTH//2, (s.HEIGHT//2)-20)))
            msg_surf = font_small.render("接続を確認して再度スタートしてください", True, (255, 255, 255))
            screen.blit(msg_surf, msg_surf.get_rect(center=(s.WIDTH//2, (s.HEIGHT//2)+20)))
        elif game_state == "READY":
            msg_surf = font_large.render("READY...?", True, (255, 255, 0))
            screen.blit(msg_surf, msg_surf.get_rect(center=(s.WIDTH//2, (s.HEIGHT//2)-20)))
            msg_surf = font_small.render("PRESS START", True, (255, 255, 255))
            screen.blit(msg_surf, msg_surf.get_rect(center=(s.WIDTH//2, (s.HEIGHT//2)+20)))
        elif game_state == "PAUSED":
            msg_surf = font_large.render("PAUSED", True, (255, 255, 0))
            screen.blit(msg_surf, msg_surf.get_rect(center=(s.WIDTH//2, s.HEIGHT//2)))
        elif game_state == "GAME_OVER":
            msg_surf = font_large.render("GAME OVER", True, (255, 0, 0))
            screen.blit(msg_surf, msg_surf.get_rect(center=(s.WIDTH//2, s.HEIGHT//2)))
        elif game_state == "CLEAR":
            msg_surf = font_large.render("STAGE CLEAR!!!", True, (0, 255, 255))
            screen.blit(msg_surf, msg_surf.get_rect(center=(s.WIDTH//2, s.HEIGHT//2)))
        # 画面更新
        pygame.display.flip()
        clock.tick(s.FPS)

# --- プログラムの実行 -------------------------------
if __name__ == "__main__":
    if not ser:
        # シリアルポートの初期化に失敗した場合、少し待ってから終了
        time.sleep(3)
    else:
        main()
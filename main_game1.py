# --- ライブラリの読み込み -------------------------
import pygame
import sys
import time
import serial
import random
import setting as s    # ゲームの各情報をまとめたsetting.py ファイルを s という名前でインポート

# --- シリアルポートの初期化 -----------------------
ser = None  # グローバルスコープでserを初期化
try:
    ser = serial.Serial(s.PORT, s.BAUDRATE, timeout=s.TIMEOUT)
    time.sleep(2)  # Arduinoのリセット完了を待つ
    print(f"ポート {s.PORT} に接続しました。")
except serial.SerialException as e:
    print("--- シリアルポートエラー ---")
    print(f"エラー: {e}")
    print(f"コントローラが接続されているか、ポート'{s.PORT}'が正しいか確認してください。")
    # serがNoneのままなので、以降の処理で通信を行わない
except Exception as e:
    print(f"予期せぬエラーが発生しました: {e}")

# --- 通信関数 -------------------------------------
def request_controller_state():
    """
    Arduinoに状態を要求し、ジョイスティックとボタンの値を取得する。
    通信エラー時は3回までリトライし、失敗した場合は"ERROR"を返す。
    """
    if not ser or not ser.is_open:
        return "ERROR"
    for _ in range(3):  # 失敗時に3回までリトライ
        try:
            ser.reset_input_buffer()
            ser.write(s.STATE_REQUEST)
            # Arduinoからの応答を待つ (4バイトのjoy + 1バイトのstart + 1バイトのpause)
            response = ser.read(6)
            if len(response) == 6:
                # 応答が正しい形式か検証
                joy_str = response[:4].decode('ascii')
                if joy_str.isdigit():
                    joy_val = int(joy_str)
                    start_btn = response[4]  # byteのまま扱う
                    pause_btn = response[5]  # byteのまま扱う
                    return joy_val, start_btn, pause_btn
                else:
                    print(f"通信エラー: 不正なジョイスティック値を受信 {response}")
            else:
                print(f"通信エラー: 応答長が不足 {len(response)} bytes")
        except Exception as e:
            print(f"request_controller_stateで例外発生: {e}")
        time.sleep(0.05)  # リトライ前に少し待つ
    print("通信エラー: 3回試行しましたが、応答を取得できませんでした。")
    return "ERROR"

def send_life_to_controller(life):
    """
    Arduinoに現在のライフ数を送信し、ACKが返ってくるか確認する。
    失敗した場合はFalseを返す。
    """
    if not ser or not ser.is_open:
        return False
    message = s.LIFE_UPDATE + bytes([life])
    for _ in range(3):  # 失敗時に3回までリトライ
        try:
            ser.write(message)
            resp = ser.read(1)
            if resp == s.ACK:
                print(f"ライフ数({life})送信成功 (ACK受信)")
                return True
            elif resp == s.NACK:
                print("通信エラー: NACKを受信しました。リトライします。")
            elif not resp:
                print(f"通信エラー: 応答がありませんでした（タイムアウト）。")
            else:
                print(f"通信エラー: 不明な応答({resp})を受信しました。")
        except Exception as e:
            print(f"send_life_to_controllerで例外発生: {e}")
        time.sleep(0.05)
    print("通信エラー: ライフ更新に3回失敗しました。")
    return False

# --- メインゲーム関数 -------------------------------
def main():
    # --- 初期化 ---
    pygame.init()
    screen = pygame.display.set_mode((s.WIDTH, s.HEIGHT))
    pygame.display.set_caption("Simple Ball Game - Serial Edition")
    clock = pygame.time.Clock()
    font_large = pygame.font.SysFont("Meiryo", 40)
    font_small = pygame.font.SysFont("Meiryo", 20)
    font_error = pygame.font.SysFont("Meiryo", 30)
    font_pause = pygame.font.SysFont("Meiryo", 30)
    font_gameover = pygame.font.SysFont("Meiryo", 40)
    
    # --- ゲームの状態変数 ---
    game_state = "READY"  # READY, PLAYING, PAUSED, GAME_OVER, CLEAR
    life = s.LIFE_MAX
    paused = True
    game_over = False
    game_started = False
    communication_error = False
    score = 0
    speed = 0
    raw_joy_x = 512
    
    # ブロック
    blocks = []
    for i in range(s.BLOCK_ROWS):
        for j in range(s.BLOCK_COLS):
            bx = s.BLOCK_START_X + j * (s.BLOCK_W + s.BLOCK_GAP)
            by = s.BLOCK_TOP_OFFSET + i * (s.BLOCK_H + s.BLOCK_GAP)
            color = s.BLOCK_COLORS[i % len(s.BLOCK_COLORS)]
            blocks.append({'rect': pygame.Rect(bx, by, s.BLOCK_W, s.BLOCK_H), 'color': color})
    
    # ボタンのチャタリング防止用
    prev_start_btn = 0
    prev_pause_btn = 0
    last_start_press_time = 0
    last_pause_press_time = 0
    last_request_time = 0
    
    # --- ゲームオブジェクトの生成 ---
    ball = pygame.Rect(s.WIDTH // 2 - s.BALL_RADIUS, 0, s.BALL_RADIUS * 2, s.BALL_RADIUS * 2)
    ball_dx, ball_dy = s.BALL_INITIAL_V
    
    racket = pygame.Rect((s.WIDTH - s.RACKET_W) // 2, s.HEIGHT - 30, s.RACKET_W, s.RACKET_H)

    # --- 初期ライフをArduinoに送信 ---
    if ser and not send_life_to_controller(life):
        communication_error = True
    
    running = True

    # --- メインループ ---------------------------------
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

        now = time.time()

        # --- 通信処理 ---
        if not communication_error and now - last_request_time > s.REQ_INTERVAL_SEC:
            state = request_controller_state()
            last_request_time = now
            
            if state == "ERROR":
                communication_error = True
                paused = True # 通信エラー時はゲームをポーズ
            else:
                raw_joy_x, start_btn, pause_btn = state

        # --- 入力に基づく状態更新 ---
        if not communication_error:
            if start_btn == ord('1') and prev_start_btn != ord('1'):
                if now - last_start_press_time > s.BUTTON_COOLDOWN_SEC:
                    if game_over:
                        life = s.LIFE_MAX
                        if not send_life_to_controller(life):
                            communication_error = True
                        game_over = False
                        paused = True
                        game_started = False
                    elif paused:
                        paused = False
                        game_started = True
                        ball.center = (s.WIDTH // 2, s.BALL_RADIUS)
                        ball_dx, ball_dy = s.BALL_INITIAL_V
                        ball_dx *= random.choice([-1, 1])
                    last_start_press_time = now
            
            if pause_btn == ord('1') and prev_pause_btn != ord('1') and not game_over:
                if now - last_pause_press_time > s.BUTTON_COOLDOWN_SEC:
                    if game_started:
                        paused = not paused
                    last_pause_press_time = now
            
            prev_start_btn = start_btn
            prev_pause_btn = pause_btn
        
        # --- ゲームロジック更新 (プレイ中のみ) ---
        if not paused and not game_over and not communication_error:
            if raw_joy_x > 512 + s.JOYSTICK_DEADZONE:
                racket.x += s.RACKET_SPEED
            elif raw_joy_x < 512 - s.JOYSTICK_DEADZONE:
                racket.x -= s.RACKET_SPEED
            
            racket.x = max(0, min(s.WIDTH - s.RACKET_W, racket.x))
            ball.x += ball_dx
            ball.y += ball_dy

            if ball.left <= 0 or ball.right >= s.WIDTH:
                ball_dx *= -1
            if ball.top <= 0:
                ball_dy *= -1
            
            if ball.colliderect(racket) and ball_dy > 0:
                ball.bottom = racket.top
                ball_dy *= -1

            if ball.top > s.HEIGHT:
                life -= 1
                if not send_life_to_controller(life):
                    communication_error = True
                
                if life <= 0:
                    game_over = True
                else:
                    ball.center = (s.WIDTH // 2, s.BALL_RADIUS)
                    ball_dx, ball_dy = s.BALL_INITIAL_V
                    ball_dx *= random.choice([-1, 1])

        # --- 描画処理 ---
        screen.fill(s.BG_COLOR)
        pygame.draw.ellipse(screen, s.BALL_COLOR, ball)
        pygame.draw.rect(screen, s.RACKET_COLOR, racket)

        status_text = font_small.render(f"life: {life}", True, s.TEXT_COLOR)
        status_text = f"LIFE: {life}  SCORE: {score}  SPEED: {speed}"
        txt_surf = font_small.render(status_text, True, (240, 240, 240))
        screen.blit(txt_surf, (10, 10))

        if communication_error:
            msg_surf = font_error.render("通信エラー", True, s.RACKET_COLOR)
            screen.blit(msg_surf, msg_surf.get_rect(center=(s.WIDTH/2, s.HEIGHT/2 - 20)))
            msg_surf2 = font_small.render("コントローラ接続を確認し再起動してください", True, s.TEXT_COLOR)
            screen.blit(msg_surf2, msg_surf2.get_rect(center=(s.WIDTH/2, s.HEIGHT/2 + 20)))
        elif game_over:
            msg_surf = font_gameover.render("GAME OVER", True, (255, 255, 0))
            screen.blit(msg_surf, msg_surf.get_rect(center=(s.WIDTH/2, s.HEIGHT/2 - 30)))
            restart_surf = font_small.render("Press Start to Restart", True, s.TEXT_COLOR)
            screen.blit(restart_surf, restart_surf.get_rect(center=(s.WIDTH/2, s.HEIGHT/2 + 20)))
        elif paused:
            pause_text = ""
            if not game_started:
                pause_text = "READY...?"
            else:
                pause_text = "PAUSED"
            
            msg_surf = font_large.render(pause_text, True, s.PAUSE_COLOR)
            screen.blit(msg_surf, msg_surf.get_rect(center=(s.WIDTH/2, s.HEIGHT/2)))

        pygame.display.flip()
        clock.tick(s.FPS)

    # --- 終了処理 ---
    if ser and ser.is_open:
        ser.close()
    pygame.quit()
    sys.exit()

# --- プログラムの実行 -------------------------------
if __name__ == "__main__":
    if not ser:
        # シリアルポートの初期化に失敗した場合、少し待ってから終了
        time.sleep(3)
    else:
        main()
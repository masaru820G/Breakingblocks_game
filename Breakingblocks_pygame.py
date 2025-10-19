"""
インストール: pip install pygame pyserial
ゲーム: Breaking Blocks (ブロック崩し) のシリアル通信版
ゲームの説明:
- ジョイスティックでパドルを操作し、ボールを跳ね返してブロックを崩すゲーム。
- ライフが0になるとゲームオーバー。
"""
# --- ライブラリの読み込み -------------------------
import pygame
import sys
import random
import time
import serial
# setting.py ファイルを s という名前でインポート
import setting as s

# --- Arduino通信クラス -----------------------------
class ArduLink:
    """Arduinoとのシリアル通信を管理するクラス"""
    def __init__(self, port, baudrate, timeout):
        # シリアルポートを初期化
        self.ser = serial.Serial(port, baudrate, timeout=timeout)
        time.sleep(2)  # Arduinoのリセット直後のために待機
        self.last_req_time = 0
        
        # Arduinoから受信するデータ
        self.joystick_x = 512 # ジョイスティックX軸 (0-1023)
        self.start_btn = 0    # スタートボタン (0 or 1)
        self.pause_btn = 0    # ポーズボタン (0 or 1)
        print(f"ポート {port} に接続しました。")

    def poll(self):
        """Arduinoに状態を要求し、データを受信する"""
        now = time.time()
        # 一定間隔で状態要求コマンドを送信
        if now - self.last_req_time >= s.REQ_INTERVAL:
            self.ser.write(s.STATE_REQUEST)
            self.last_req_time = now

        # Arduinoからデータが来ていれば読み込む
        if self.ser.in_waiting > 0:
            line = self.ser.readline().decode(errors='ignore').strip()
            # "jx,st,pau" の形式のデータをパース
            if ',' in line:
                try:
                    joy, st, pau = line.split(',')
                    self.joystick_x = int(joy)
                    self.start_btn = int(st)
                    self.pause_btn = int(pau)
                except (ValueError, IndexError):
                    pass # ゴミデータや形式不正は無視

    def set_lives(self, n):
        """Arduinoに現在のライフ数を送信する"""
        try:
            # コマンド + ライフ数 を送信
            message = s.LIFE_UPDATE + bytes([n])
            self.ser.write(message)
            # ArduinoからのACK(成功応答)を待つ
            response = self.ser.read(1)
            if response == s.ACK:
                print(f"ライフ数を {n} に設定しました (ACK受信)")
            else:
                print(f"ライフ数設定の応答が不正です: {response}")
        except Exception as e:
            print(f"ライフ数送信中にエラー: {e}")

    def close(self):
        """シリアルポートを閉じる"""
        if self.ser and self.ser.is_open:
            self.ser.close()
            print("ポート接続を閉じました。")

# --- メインゲーム関数 -------------------------------
def main():
    # --- 初期化 ---
    pygame.init()
    screen = pygame.display.set_mode((s.WIDTH, s.HEIGHT))
    pygame.display.set_caption("Breaking Blocks - Serial Edition")
    clock = pygame.time.Clock()
    font_large = pygame.font.SysFont("Meiryo", 50)
    font_small = pygame.font.SysFont("Meiryo", 30)

    # --- 通信オブジェクトの生成 ---
    link = ArduLink(s.PORT, s.BAUDRATE, s.TIMEOUT)

    # --- ゲームの状態変数 ---
    game_state = "READY"  # READY, PLAYING, PAUSED, GAME_OVER, CLEAR
    lives = s.LIVES_MAX
    score = 0
    
    # --- ゲームオブジェクトの生成 ---
    # ボール
    ball_rect = pygame.Rect(s.WIDTH // 2, s.HEIGHT // 2, s.BALL_R * 2, s.BALL_R * 2)
    ball_vx, ball_vy = 0, 0
    
    # ラケット
    racket_rect = pygame.Rect((s.WIDTH - s.RACKET_W) // 2, s.HEIGHT - s.RACKET_H - 20, s.RACKET_W, s.RACKET_H)

    # ブロック
    blocks = []
    for i in range(s.BLOCK_ROWS):
        for j in range(s.BLOCK_COLS):
            bx = s.BLOCK_START_X + j * (s.BLOCK_W + s.BLOCK_GAP)
            by = s.BLOCK_TOP_OFFSET + i * (s.BLOCK_H + s.BLOCK_GAP)
            color = s.BLOCK_COLORS[i % len(s.BLOCK_COLORS)]
            blocks.append({'rect': pygame.Rect(bx, by, s.BLOCK_W, s.BLOCK_H), 'color': color})

    # --- 初期ライフをArduinoに送信 ---
    link.set_lives(lives)

    # --- メインループ ---------------------------------
    while True:
        # ==== 1. 入力処理 (イベントとシリアル) ====
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                link.close()
                pygame.quit()
                sys.exit()

        link.poll() # シリアル通信でArduinoの状態を取得

        # ==== 2. ゲーム状態に応じた更新処理 ====
        if game_state == "READY" and link.start_btn:
            game_state = "PLAYING"
            ball_rect.center = (s.WIDTH // 2, s.HEIGHT // 2)
            ball_vx, ball_vy = random.choice([-1, 1]) * s.BALL_INITIAL_V[0], s.BALL_INITIAL_V[1]
            time.sleep(0.2) 

        if game_state == "PLAYING" and link.pause_btn:
            game_state = "PAUSED"
            time.sleep(0.2)
        
        elif game_state == "PAUSED" and link.pause_btn:
            game_state = "PLAYING"
            time.sleep(0.2)

        if (game_state == "GAME_OVER" or game_state == "CLEAR") and link.start_btn:
            lives = s.LIVES_MAX
            score = 0
            blocks.clear()
            for i in range(s.BLOCK_ROWS):
                for j in range(s.BLOCK_COLS):
                    bx = s.BLOCK_START_X + j * (s.BLOCK_W + s.BLOCK_GAP)
                    by = s.BLOCK_TOP_OFFSET + i * (s.BLOCK_H + s.BLOCK_GAP)
                    color = s.BLOCK_COLORS[i % len(s.BLOCK_COLORS)]
                    blocks.append({'rect': pygame.Rect(bx, by, s.BLOCK_W, s.BLOCK_H), 'color': color})
            link.set_lives(lives)
            game_state = "READY"
            ball_vx, ball_vy = 0, 0
            time.sleep(0.2)

        if game_state == "PLAYING":
            racket_rect.x = int((link.joystick_x / 1023) * (s.WIDTH - s.RACKET_W))
            
            ball_rect.x += ball_vx
            ball_rect.y += ball_vy

            if ball_rect.left < 0 or ball_rect.right > s.WIDTH:
                ball_vx *= -1
            if ball_rect.top < 0:
                ball_vy *= -1

            if ball_rect.colliderect(racket_rect) and ball_vy > 0:
                ball_vy *= -1
                ball_rect.bottom = racket_rect.top 

            for block in blocks[:]:
                if ball_rect.colliderect(block['rect']):
                    blocks.remove(block)
                    ball_vy *= -1
                    score += 10
                    break 
            
            if not blocks:
                game_state = "CLEAR"
                ball_vx, ball_vy = 0, 0

            if ball_rect.top > s.HEIGHT:
                lives -= 1
                link.set_lives(max(lives, 0)) 
                if lives <= 0:
                    game_state = "GAME_OVER"
                    ball_vx, ball_vy = 0, 0
                else:
                    game_state = "READY"
                    ball_vx, ball_vy = 0, 0
                    racket_rect.centerx = s.WIDTH // 2

        # ==== 3. 描画処理 ====
        screen.fill(s.BG_COLOR)
        
        pygame.draw.circle(screen, s.BALL_COLOR, ball_rect.center, s.BALL_R)
        pygame.draw.rect(screen, s.PAD_COLOR, racket_rect)
        for block in blocks:
            pygame.draw.rect(screen, block['color'], block['rect'])

        status_text = f"LIVES: {lives}  SCORE: {score}"
        txt_surf = font_small.render(status_text, True, (240, 240, 240))
        screen.blit(txt_surf, (10, 10))
        
        if game_state == "READY":
            msg_surf = font_large.render("PRESS START", True, (255, 255, 0))
            screen.blit(msg_surf, msg_surf.get_rect(center=(s.WIDTH/2, s.HEIGHT/2)))
        elif game_state == "PAUSED":
            msg_surf = font_large.render("PAUSED", True, (255, 255, 0))
            screen.blit(msg_surf, msg_surf.get_rect(center=(s.WIDTH/2, s.HEIGHT/2)))
        elif game_state == "GAME_OVER":
            msg_surf = font_large.render("GAME OVER", True, (255, 0, 0))
            screen.blit(msg_surf, msg_surf.get_rect(center=(s.WIDTH/2, s.HEIGHT/2)))
        elif game_state == "CLEAR":
            msg_surf = font_large.render("STAGE CLEAR!", True, (0, 255, 255))
            screen.blit(msg_surf, msg_surf.get_rect(center=(s.WIDTH/2, s.HEIGHT/2)))

        pygame.display.flip()
        clock.tick(s.FPS)

# --- プログラムの実行 -------------------------------
if __name__ == "__main__":
    try:
        main()
    except serial.SerialException as e:
        print("--- シリアルポートエラー ---")
        print(f"エラー: {e}")
        print(f"ポート'{s.PORT}'に接続できませんでした。")
        print("1. ArduinoがPCに接続されているか確認してください。")
        print("2. スクリプト内の PORT の名前が正しいか確認してください。")
        print("3. 他のプログラム（Arduino IDEのシリアルモニタなど）がポートを使用していないか確認してください。")
    except FileNotFoundError:
        print("--- ファイルエラー ---")
        print("エラー: 'setting.py' が見つかりません。")
        print("メインのスクリプトと同じフォルダに 'setting.py' を配置してください。")
    except Exception as e:
        print(f"予期せぬエラーが発生しました: {e}")
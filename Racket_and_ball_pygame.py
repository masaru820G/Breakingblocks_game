#--- ライブラリの読み込み＆基本設定--------------------
import pygame
import sys
import random
pygame.init()
# 400〜800px のあいだでランダムに画面サイズを決定
WIDTH  = random.randint(400, 1000)  #(ゲーム開始時にランダムに設定 → 400<=WiDTH<=1000)
HEIGHT = random.randint(300, 600)   #(ゲーム開始時にランダムに設定 → 300<=HEIGHT<=600)
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Breaking blocks")
clock = pygame.time.Clock()

# --- ボール -------------------------------
BALL_R = 15 # ボール半径
ball_x = random.randint(BALL_R, WIDTH  - BALL_R)    # ボールの初期位置（画面内でランダム）
ball_y = random.randint(BALL_R, HEIGHT // 2)        # ボールの初期位置（画面上半分でランダム）
ball_vx, ball_vy = 4, 4 # ボールの初速（x方向, y方向）
BALL_COLOR = (255, 120, 120)        # ボールの色

# --- ラケット ----------------------------
racket_W, racket_H = 100, 15
RACKET_x = (WIDTH - racket_W) // 2    # ラケットの初期位置（画面中央）
RACKET_y = HEIGHT - racket_H - 10      # ラケットの初期位置（画面下部）
PAD_SPEED = 6
PAD_COLOR = (120, 200, 255)

# --- ブロック----------------------------
racket_W, racket_H = 100, 15
RACKET_x = (WIDTH - racket_W) // 2    # ラケットの初期位置（画面中央）
RACKET_y = HEIGHT - racket_H - 10      # ラケットの初期位置（画面下部）
PAD_SPEED = 6
PAD_COLOR = (120, 200, 255)


# --- main文--------------------------------------
while True:
    # ==== 入力処理 ====
    for ev in pygame.event.get():
        if ev.type == pygame.QUIT:
            pygame.quit(); sys.exit()

    keys = pygame.key.get_pressed()
    if keys[pygame.K_LEFT]:
        RACKET_x -= PAD_SPEED
    if keys[pygame.K_RIGHT]:
        RACKET_x += PAD_SPEED
    RACKET_x = max(0, min(WIDTH - racket_W, RACKET_x))  # 画面外に出さない

    # ==== 物理演算 ====
    ball_x += ball_vx
    ball_y += ball_vy

    # 壁バウンド
    if ball_x - BALL_R <= 0 or ball_x + BALL_R >= WIDTH:
        ball_vx = -ball_vx
    if ball_y - BALL_R <= 0:
        ball_vy = -ball_vy

    # ラケット当たり判定（下方向に来たときだけ）
    if (ball_y + BALL_R >= RACKET_y) and (RACKET_x <= ball_x <= RACKET_x + racket_W) and ball_vy > 0:
        ball_vy = -ball_vy
        # のめり込み防止で少し戻す
        ball_y = RACKET_y - BALL_R - 1

    # 底に落ちたらリセット（ゲームオーバー扱い）
    if ball_y - BALL_R > HEIGHT:
        ball_x = random.randint(BALL_R, WIDTH - BALL_R)
        ball_y = random.randint(BALL_R, HEIGHT // 2)
        ball_vx, ball_vy = random.choice([-4, 4]), 4

    # ==== 描画 ====
    screen.fill((40, 40, 40))
    pygame.draw.circle(screen, BALL_COLOR, (ball_x, ball_y), BALL_R)
    pygame.draw.rect(screen, PAD_COLOR, (RACKET_x, RACKET_y, racket_W, racket_H))
    pygame.display.flip()
    clock.tick(60)   # 60 FPS
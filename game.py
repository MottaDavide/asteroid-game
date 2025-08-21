# filename: space_game.py
import math, random, sys, time
import pygame

# -----------------------------
# Helpers matematici / vettori
# -----------------------------
Vec = pygame.math.Vector2
TAU = math.tau

def clamp(v, lo, hi): return max(lo, min(hi, v))
def angle_wrap(a):
    while a <= -math.pi: a += TAU
    while a > math.pi: a -= TAU
    return a

# -----------------------------
# Config gioco
# -----------------------------
W, H = 960, 600
CENTER = Vec(W/2, H/2)
BG = (7, 9, 14)
WHITE = (240, 240, 255)

# -----------------------------
# Entità
# -----------------------------
class Particle:
    __slots__ = ("p","v","life","max","size","color")
    def __init__(self, p, v, life, size, color):
        self.p = Vec(p)
        self.v = Vec(v)
        self.life = life
        self.max = life
        self.size = size
        self.color = color
    def update(self, dt):
        self.life -= dt
        self.p += self.v
        wrap(self.p)
        return self.life > 0
    def draw(self, s):
        a = clamp(self.life/self.max, 0, 1)
        col = (*self.color[:3], int(255*a))
        surf = pygame.Surface((self.size*2, self.size*2), pygame.SRCALPHA)
        pygame.draw.circle(surf, col, (self.size, self.size), self.size)
        s.blit(surf, (self.p.x-self.size, self.p.y-self.size))

class Bullet:
    __slots__ = ("p","v","ttl","r","friendly")
    def __init__(self, p, v, friendly=True):
        self.p = Vec(p)
        self.v = Vec(v)
        self.ttl = 1.2
        self.r = 3
        self.friendly = friendly
    def update(self, dt):
        self.ttl -= dt
        self.p += self.v
        wrap(self.p)
        return self.ttl > 0
    def draw(self, s):
        pygame.draw.circle(s, WHITE, self.p, self.r)

class Asteroid:
    __slots__ = ("p","v","r","spin","a","verts","hp")
    def __init__(self, p=None, r=None):
        self.p = Vec(p) if p is not None else Vec(random.uniform(0, W), random.uniform(0, H))
        self.v = Vec(random.uniform(-0.25,0.25), random.uniform(-0.25,0.25))
        self.r = r if r else random.uniform(26, 60)
        self.spin = random.uniform(-0.7, 0.7)
        self.a = random.uniform(0, TAU)
        self.verts = random.randint(7, 11)
        self.hp = max(1, int(self.r/20))
    def update(self, dt, world_speed):
        self.a += self.spin*dt
        self.p += self.v * world_speed
        wrap(self.p)
    def draw(self, s):
        pts = []
        for i in range(self.verts):
            t = i/self.verts * TAU
            rr = self.r * (0.75 + math.sin(i*1.37 + self.a)*0.07 + random.random()*0.06)
            x = math.cos(t+self.a)*rr + self.p.x
            y = math.sin(t+self.a)*rr + self.p.y
            pts.append((x,y))
        pygame.draw.polygon(s, (200,210,215), pts, width=2)

class PowerUp:
    __slots__ = ("p","v","kind","ttl","r")
    # kind: 'repair' | 'rapid' | 'shield'
    def __init__(self, p, kind):
        self.p = Vec(p)
        self.v = Vec(random.uniform(-0.2,0.2), random.uniform(-0.2,0.2))
        self.kind = kind
        self.ttl = 12.0
        self.r = 10
    def update(self, dt, world_speed):
        self.ttl -= dt
        self.p += self.v * world_speed
        wrap(self.p)
        return self.ttl > 0
    def draw(self, s, t):
        col = (128,216,255) if self.kind=='shield' else (255,213,79) if self.kind=='rapid' else (165,214,167)
        r = self.r
        rect = pygame.Rect(self.p.x - r, self.p.y - r, r*2, r*2)
        pygame.draw.rect(s, col, rect, width=2)

class Enemy:
    __slots__ = ("p","v","a","cooldown","fire_rate","r","hp","brain","dash")
    def __init__(self):
        side = random.randint(0,3)
        ex = 0 if side==0 else (W-1 if side==2 else random.uniform(0, W))
        ey = 0 if side==1 else (H-1 if side==3 else random.uniform(0, H))
        self.p = Vec(ex, ey)
        self.v = Vec(0,0)
        self.a = random.uniform(0, TAU)
        self.cooldown = random.uniform(0.5, 1.2)
        self.fire_rate = random.uniform(0.45, 0.75)
        self.r = 13
        self.hp = 40
        self.brain = random.random()
        self.dash = 0.0
    def update(self, dt, player, bullets, world_speed):
        # targeting toroidale
        candidates = [
            player.p - self.p,
            (player.p + Vec(W,0)) - self.p,
            (player.p + Vec(-W,0)) - self.p,
            (player.p + Vec(0,H)) - self.p,
            (player.p + Vec(0,-H)) - self.p,
        ]
        to_player = min(candidates, key=lambda v: v.length_squared())
        desired = math.atan2(to_player.y, to_player.x)

        turn_speed = (1.8 + 0.8*self.brain) * dt
        diff = angle_wrap(desired - self.a)
        self.a += clamp(diff, -turn_speed, turn_speed)

        thrust = 0.7
        forward = Vec(math.cos(self.a), math.sin(self.a))
        self.v += forward * thrust * dt * 60
        self.v *= 0.996

        self.cooldown -= dt
        d = to_player.length()
        if self.cooldown <= 0 and player.alive:
            if abs(diff) < 0.22 and d < min(W,H)*0.6:
                # fire
                dir = Vec(math.cos(self.a + random.uniform(-0.04,0.04)),
                          math.sin(self.a + random.uniform(-0.04,0.04)))
                bullets.append(Bullet(self.p + dir*16, dir*5.4, friendly=False))
                self.cooldown = self.fire_rate

        if self.dash <= 0 and random.random() < 0.005:
            self.dash = 0.2
            perp = self.a + (math.pi/2 if random.random()<0.5 else -math.pi/2)
            self.v += Vec(math.cos(perp), math.sin(perp)) * 8
        self.dash -= dt

        self.p += self.v * world_speed
        wrap(self.p)
    def draw(self, s):
        r = self.r
        pts = [
            (self.p.x + math.cos(self.a)*(r+2), self.p.y + math.sin(self.a)*(r+2)),
            (self.p.x + math.cos(self.a+2.5)*r*0.9, self.p.y + math.sin(self.a+2.5)*r*0.9),
            (self.p.x + math.cos(self.a)*r*0.2, self.p.y + math.sin(self.a)*r*0.2),
            (self.p.x + math.cos(self.a-2.5)*r*0.9, self.p.y + math.sin(self.a-2.5)*r*0.9),
        ]
        pygame.draw.polygon(s, (255,138,128), pts, width=2)
        # nose light
        pygame.draw.circle(s, (255,138,128), (int(self.p.x + math.cos(self.a)*r*0.6),
                                              int(self.p.y + math.sin(self.a)*r*0.6)), 2)

class Player:
    __slots__ = ("p","v","a","r","hp","shield","fire_cd","rapid","dash","score","alive")
    def __init__(self):
        self.p = Vec(CENTER)
        self.v = Vec(0,0)
        self.a = -math.pi/2
        self.r = 14
        self.hp = 100
        self.shield = 0
        self.fire_cd = 0
        self.rapid = 0
        self.dash = 0
        self.score = 0
        self.alive = True
    def update(self, dt, keys, bullets, particles):
        if not self.alive: return
        # rotazione
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            self.a -= 0.12*TAU*dt
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            self.a += 0.12*TAU*dt

        thrusting = keys[pygame.K_w] or keys[pygame.K_UP]
        braking   = keys[pygame.K_s] or keys[pygame.K_DOWN]
        thrust_power = (0.85 if thrusting else 0) + (-0.6 if braking else 0)

        forward = Vec(math.cos(self.a), math.sin(self.a))
        self.v += forward * (thrust_power * 60 * dt)
        self.v *= 0.995

        # dash laterale
        if self.dash <= 0 and (keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]):
            self.dash = 0.25
            side = self.a + (math.pi/2 if random.random()<0.5 else -math.pi/2)
            self.v += Vec(math.cos(side), math.sin(side)) * 9

        self.dash -= dt
        self.p += self.v
        wrap(self.p)

        # thruster particles
        if thrust_power != 0:
            back = Vec(math.cos(self.a+math.pi), math.sin(self.a+math.pi))
            for _ in range(2):
                particles.append(Particle(
                    self.p + back*self.r,
                    back*random.uniform(1.5,3.2) + Vec(math.cos(random.random()*TAU), math.sin(random.random()*TAU))*0.7,
                    random.uniform(0.15,0.35),
                    random.uniform(1.2,2.4),
                    (255,217,163) if thrust_power>0 else (143,211,255)
                ))

        # sparo
        self.fire_cd -= dt
        fire_interval = 0.08 if self.rapid>0 else 0.16
        if self.fire_cd <= 0 and keys[pygame.K_SPACE]:
            dir_ang = self.a + random.uniform(-0.015, 0.015)
            dirv = Vec(math.cos(dir_ang), math.sin(dir_ang))
            bullets.append(Bullet(self.p + dirv*16, dirv*7, friendly=True))
            # muzzle flash
            particles.append(Particle(self.p + dirv*(self.r+6), dirv, 0.08, 3, (255,249,196)))
            self.fire_cd = fire_interval
        self.rapid -= dt

    def damage(self, dmg, particles):
        if not self.alive: return
        remaining = dmg
        if self.shield > 0:
            block = min(self.shield, remaining)
            self.shield -= block
            remaining -= block
        if remaining > 0:
            self.hp -= remaining
            particles.append(Particle(self.p, Vec(0,0), 0.15, 4, (210,231,255)))
            if self.hp <= 0:
                self.alive = False
                explode(self.p, particles, (255,255,255), 36, 3.5)
                explode(self.p, particles, (160,207,255), 24, 2.5)

    def draw(self, s, t):
        # hull
        r=self.r
        pts = [
            (self.p.x + math.cos(self.a)*(r+4), self.p.y + math.sin(self.a)*(r+4)),
            (self.p.x + math.cos(self.a+2.5)*r*0.8, self.p.y + math.sin(self.a+2.5)*r*0.8),
            (self.p.x + math.cos(self.a)*r*0.5, self.p.y + math.sin(self.a)*r*0.5),
            (self.p.x + math.cos(self.a-2.5)*r*0.8, self.p.y + math.sin(self.a-2.5)*r*0.8),
        ]
        pygame.draw.polygon(s, (144,202,249), pts, width=2)
        # canopy
        pygame.draw.circle(s, (144,202,249,60), (int(self.p.x + math.cos(self.a)*r*0.1), int(self.p.y + math.sin(self.a)*r*0.1)), int(r*0.35), width=0)
        # wing tips
        pygame.draw.line(s, (144,202,249), 
                         (self.p.x + math.cos(self.a+2.7)*r*0.7, self.p.y + math.sin(self.a+2.7)*r*0.7),
                         (self.p.x + math.cos(self.a+2.9)*r*0.3, self.p.y + math.sin(self.a+2.9)*r*0.3), 2)
        pygame.draw.line(s, (144,202,249), 
                         (self.p.x + math.cos(self.a-2.7)*r*0.7, self.p.y + math.sin(self.a-2.7)*r*0.7),
                         (self.p.x + math.cos(self.a-2.9)*r*0.3, self.p.y + math.sin(self.a-2.9)*r*0.3), 2)
        # shield
        if self.shield > 0:
            pygame.draw.circle(s, (144,202,249,100), (int(self.p.x), int(self.p.y)), int(r+5+2*math.sin(t*6)), width=3)

# -----------------------------
# Utility di gioco
# -----------------------------
def wrap(p: Vec):
    if p.x < 0: p.x += W
    if p.y < 0: p.y += H
    if p.x >= W: p.x -= W
    if p.y >= H: p.y -= H

def dist2(a: Vec, b: Vec):
    dx = abs(a.x - b.x)
    dy = abs(a.y - b.y)
    if dx > W*0.5: dx = W - dx
    if dy > H*0.5: dy = H - dy
    return dx*dx + dy*dy

def explode(pos, particles, color, count, speed):
    for _ in range(count):
        ang = random.random()*TAU
        particles.append(Particle(Vec(pos), Vec(math.cos(ang), math.sin(ang))*random.uniform(0.2, speed), random.uniform(0.5,1.1), random.uniform(2,4), color))

def spawn_power(pos):
    r = random.random()
    kind = 'repair' if r<0.5 else ('rapid' if r<0.78 else 'shield')
    return PowerUp(pos, kind)

# -----------------------------
# Gioco principale
# -----------------------------
def main():
    pygame.init()
    pygame.display.set_caption("VOID RODEO — Python Edition")
    screen = pygame.display.set_mode((W, H))
    clock = pygame.time.Clock()
    font_small = pygame.font.SysFont("consolas, menlo, monospace", 16)
    font_big   = pygame.font.SysFont("consolas, menlo, monospace", 36, bold=True)

    # stelle di sfondo
    stars = [(random.uniform(0,W), random.uniform(0,H), random.uniform(0.3,1.0)) for _ in range(int((W*H)/9000))]

    def reset():
        nonlocal stars
        player = Player()
        bullets = []
        asteroids = [Asteroid() for _ in range(max(6, (W+H)//300))]
        enemies = [Enemy()]
        particles = []
        drops = []
        t = 0.0
        spawn_ast_cd = 0.0
        spawn_ai_cd = 6.0
        world_speed = 1.0
        hi = 0
        return player, bullets, asteroids, enemies, particles, drops, t, spawn_ast_cd, spawn_ai_cd, world_speed, hi

    player, bullets, asteroids, enemies, particles, drops, t, spawn_ast_cd, spawn_ai_cd, world_speed, hiscore = reset()
    state = "menu"  # menu | playing | paused | gameover

    # high score locale
    try:
        import os, json
        hs_path = os.path.join(os.path.expanduser("~"), ".void_rodeo_hiscore.json")
        if os.path.exists(hs_path):
            with open(hs_path, "r") as f:
                hiscore = int(json.load(f).get("hiscore", 0))
    except Exception:
        pass

    running = True
    last_time = time.perf_counter()

    while running:
        now = time.perf_counter()
        dt = min(0.033, now - last_time)
        last_time = now
        t += dt

        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                running = False
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    running = False
                if e.key == pygame.K_p and state == "playing":
                    state = "paused"
                elif e.key == pygame.K_p and state == "paused":
                    state = "playing"
                if e.key == pygame.K_r:
                    player, bullets, asteroids, enemies, particles, drops, t, spawn_ast_cd, spawn_ai_cd, world_speed, _ = reset()
                    state = "playing"
                if state in ("menu", "gameover") and e.key in (pygame.K_SPACE, pygame.K_RETURN):
                    player, bullets, asteroids, enemies, particles, drops, t, spawn_ast_cd, spawn_ai_cd, world_speed, _ = reset()
                    state = "playing"

        keys = pygame.key.get_pressed()

        # UPDATE
        if state == "playing":
            world_speed = 1 + min(1.8, t/90)

            player.update(dt, keys, bullets, particles)

            # enemies
            for en in enemies[:]:
                en.update(dt, player, bullets, world_speed)
                # collide player
                if player.alive and dist2(en.p, player.p) < (en.r + player.r)**2:
                    player.damage(18, particles)
                    en.hp -= 18
                    en.v += (en.p - player.p).normalize() * 7 if en.p != player.p else Vec(0,0)
                if en.hp <= 0:
                    explode(en.p, particles, (255,209,209), 20, 3)
                    if random.random() < 0.4: drops.append(spawn_power(en.p))
                    enemies.remove(en)
                    player.score += 60

            # asteroids
            for a in asteroids[:]:
                a.update(dt, world_speed)
                if player.alive and dist2(a.p, player.p) < (a.r + player.r)**2:
                    player.damage(22, particles)
                    # push apart
                    dirv = (player.p - a.p)
                    if dirv.length_squared() > 0: dirv = dirv.normalize()
                    player.v += dirv * 7

            # bullets
            for b in bullets[:]:
                if not b.update(dt):
                    bullets.remove(b)
                    continue
                # hit asteroid
                hit_any = False
                for a in asteroids[:]:
                    if dist2(b.p, a.p) < (a.r + b.r)**2:
                        a.hp -= 1 if b.friendly else 0.5
                        particles.append(Particle(b.p, Vec(0,0), 0.2, 3, (255,217,163)))
                        bullets.remove(b); hit_any=True
                        if a.hp <= 0 or a.r <= 18:
                            # split
                            if a.r > 26:
                                for _ in range(2):
                                    child = Asteroid(a.p, r=a.r*random.uniform(0.45,0.6))
                                    child.v = a.v + Vec(math.cos(random.random()*TAU), math.sin(random.random()*TAU))*random.uniform(0.6,1.2)
                                    asteroids.append(child)
                            explode(a.p, particles, (255,231,194), 28, 3)
                            if random.random() < 0.17: drops.append(spawn_power(a.p))
                            asteroids.remove(a)
                            if b.friendly: player.score += 20
                        break
                if hit_any: continue
                # hit enemy/player
                if b.friendly:
                    for en in enemies[:]:
                        if dist2(b.p, en.p) < (en.r + b.r)**2:
                            en.hp -= 18
                            particles.append(Particle(b.p, Vec(0,0), 0.2, 3, (255,209,209)))
                            bullets.remove(b); break
                else:
                    if player.alive and dist2(b.p, player.p) < (player.r + b.r)**2:
                        bullets.remove(b)
                        player.damage(12, particles)
                        particles.append(Particle(b.p, Vec(0,0), 0.2, 3, (209,231,255)))

            # powerups
            for d in drops[:]:
                if not d.update(dt, world_speed):
                    drops.remove(d); continue
                if player.alive and dist2(d.p, player.p) < (player.r + d.r)**2:
                    if d.kind == 'repair': player.hp = clamp(player.hp + 25, 0, 100)
                    if d.kind == 'shield': player.shield = clamp(player.shield + 40, 0, 100)
                    if d.kind == 'rapid':  player.rapid = max(player.rapid, 8.0)
                    drops.remove(d)

            # particles
            particles[:] = [p for p in particles if p.update(dt)]

            # spawn pacing
            spawn_ast_cd -= dt
            spawn_ai_cd -= dt
            if spawn_ast_cd <= 0 and len(asteroids) < 18:
                spawn_ast_cd = (2.5 - 1.3*min(1, t/120)) / world_speed
                asteroids.append(Asteroid())
            if spawn_ai_cd <= 0 and len(enemies) < 4:
                spawn_ai_cd = (8 - 4*min(1, t/120)) / world_speed
                enemies.append(Enemy())

            # game over
            if not player.alive:
                state = "gameover"
                hiscore = max(hiscore, player.score)
                # salva hi
                try:
                    import os, json
                    hs_path = os.path.join(os.path.expanduser("~"), ".void_rodeo_hiscore.json")
                    with open(hs_path, "w") as f:
                        json.dump({"hiscore": hiscore}, f)
                except Exception:
                    pass

        # RENDER
        screen.fill(BG)

        # starfield parallax
        for x,y,z in stars:
            sx = (x - player.v.x*0.05*z) % W
            sy = (y - player.v.y*0.05*z) % H
            alpha = int(90 + 165*(0.25 + 0.75*abs(math.sin((x+y+t*60)*0.002))))
            col = (255,255,255,alpha)
            surf = pygame.Surface((2,2), pygame.SRCALPHA)
            surf.fill(col)
            screen.blit(surf, (sx, sy))

        # draw powerups / asteroids / enemies / bullets / player / particles
        for d in drops: d.draw(screen, t)
        for a in asteroids: a.draw(screen)
        for e in enemies: e.draw(screen)
        for b in bullets: b.draw(screen)
        for p in particles: p.draw(screen)
        if player.alive: player.draw(screen, t)

        # HUD
        def badge(x, y, label, value, color):
            text = f"{label}: {value}"
            surf = font_small.render(text, True, color)
            pad = 6
            rect = surf.get_rect(topleft=(x, y)).inflate(12,8)
            pygame.draw.rect(screen, (255,255,255,20), rect, border_radius=999)
            pygame.draw.rect(screen, (255,255,255,40), rect, width=1, border_radius=999)
            screen.blit(surf, (rect.x+pad, rect.y+4))
        badge(12, 10, "HP", int(player.hp), (239,154,154))
        badge(100,10, "Shield", int(player.shield), (144,202,249))
        badge(220,10, "Score", player.score, (255,224,130))

        # Hi-score
        hs_surf = font_small.render(f"Hi-Score: {hiscore}", True, (220,220,220))
        screen.blit(hs_surf, (W - hs_surf.get_width() - 12, 12))

        # Overlays
        if state in ("menu","paused","gameover"):
            title = "VOID RODEO"
            t_surf = font_big.render(title, True, (230,235,255))
            screen.blit(t_surf, ((W - t_surf.get_width())/2, H*0.25))
            help_txt = "W/↑ thrust · A/← left · D/→ right · Space fire · Shift dash · P pause · R restart"
            h_surf = font_small.render(help_txt, True, (210,210,220))
            screen.blit(h_surf, ((W - h_surf.get_width())/2, H*0.25 + 50))
            if state == "menu":
                press = "Press ENTER or SPACE to Start"
            elif state == "paused":
                press = "Paused — Press P to Resume or R to Restart"
            else:
                press = "Game Over — Press R to Play Again"
            p_surf = font_small.render(press, True, (230,230,240))
            screen.blit(p_surf, ((W - p_surf.get_width())/2, H*0.25 + 80))

        pygame.display.flip()
        clock.tick(60)

    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
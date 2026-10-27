"""
diag_ia.py - Instrumento de diagnostico de la IA y del arbitro.

Medir sin instrumentar de mas: se cuentan los golpes acumulados en el momento
en que se prepara CADA saque (preparar_saque se llama una vez por punto), que
es un punto de corte inequivoco. Antes contando en _al_rebotar salian
números que no cuadraban con el marcador, porque _al_rebotar se sigue
llamando con el punto ya cerrado.

AMPLIADO: se cruza cada punto con el ULTIMO golpe que se hizo antes de que el
arbitro lo llamara (familia, velocidad, distancia de contacto, altura,
rebotes), con la posicion de la pelota al llamar (para ver si el fuera es
largo o ancho) y con quien servia (porcentaje real del sacador). Eso dice
QUIEN regala el punto: sin cruzar, "78% OUT" no dice si falla el receptor o
el sacador.
"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.sim import match as M
from src.sim import player as P


def jugar(n_partidos=6, dt=1 / 60, max_frames=60 * 60 * 6):
    golpes_por_punto = []
    causas = Counter()
    golpes = [0]
    stats = Counter()
    ultimo = {'i': None}
    servidor = {'eq': None}
    marcos = []   # un registro por punto: llamada, ganador, ultimo golpe

    orig_golpear = M.Partido.golpear
    orig_preparar = M.Partido.preparar_saque
    orig_posicionar = P.Player.ai_posicionar
    orig_al_rebotar = M.Partido._al_rebotar
    rastros: list = []   # (n_rebote, x, z) de cada rebote, en orden
    en_reb1: dict = {}   # idx -> (x, z, _obj) de cada jugador en el rebote 1
    donde_dmin: list = [None] * 4   # idx -> (bx, bz, px, pz) en el dmin
    traza: list = []    # traza frame a frame de los primeros puntos
    # por vuelo: frames en los que cada jugador PODIA golpear (distancia
    # <= alcance, altura golpeable, sin swing en curso) y distancia minima
    # a la pelota durante esos frames. Sirve para separar "no llego"
    # (posicionamiento) de "llego y no le pegaron" (puertas de la IA).
    pudo = [0] * 4
    dmin = [99.0] * 4
    # por que no pego estando en alcance: en swing, caido (tras buceo) o
    # buceando. Separar estos casos dice si la IA llega y se queda bloqueada.
    pudo_swing = [0] * 4
    pudo_caido = [0] * 4
    pudo_dive = [0] * 4
    buceos = [0] * 4          # buceos por vuelo y jugador
    buceo_info = [[] for _ in range(4)]   # (dist, altura, vz) al bucear
    prev_dive = [0.0] * 4
    # ¿el buceo llega a golpear? Un buceo que no pega deja 0,9 s en el suelo
    # y regala el punto: solo vale la pena si la tasa de exito es alta.
    dives_tot = [0] * 4
    dives_pego = [0] * 4
    dives_fallo = [0] * 4
    pend = [False] * 4
    prev_swing = [0.0] * 4

    def _reiniciar_pudo():
        for i in range(4):
            pudo[i] = 0
            dmin[i] = 99.0
            donde_dmin[i] = None
            pudo_swing[i] = 0
            pudo_caido[i] = 0
            pudo_dive[i] = 0
            buceos[i] = 0
            buceo_info[i] = []

    def al_rebotar_instr(self):
        b = self.ball.ball
        rastros.append((b.bounces, b.x, b.z))
        if b.bounces == 1:
            # posiciones y objetivo de cada jugador EN EL PRIMER REBOTE:
            # sirve para ver si el que debia devolver estaba atrasado y
            # donde tenia fijado el objetivo
            en_reb1.clear()
            for pl in self.jugadores:
                en_reb1[pl.idx] = (pl.x, pl.z, tuple(getattr(pl, '_obj', None)
                                                     or (b.x, 99.0)))
        return orig_al_rebotar(self)

    def golpear_instr(self, jugador, boton, direccion, **kw):
        r = orig_golpear(self, jugador, boton, direccion, **kw)
        if r is not None:
            golpes[0] += 1
            _reiniciar_pudo()      # empieza un vuelo nuevo
            b = self.ball.ball
            sh = M.shots.shot(r)
            ultimo['i'] = {
                'fam': sh.family,
                'sp': (b.vx * b.vx + b.vz * b.vz) ** 0.5,
                'vz': sh.vz,
                'eq': jugador.idx % 2,
                'lado': jugador.lado,
                'y': b.y,
                'reb': b.bounces,
                'n': golpes[0],
                'cx': b.x,
                'cz': b.z,
                'ang': direccion,
                'dist': ((b.x - jugador.x) ** 2
                         + (b.z - jugador.z) ** 2) ** 0.5,
                'boton': boton,
                'r0': len(rastros),
            }
        return r

    def preparar_instr(self):
        # corte limpio: aqui termina el punto anterior
        if golpes[0] > 0 or not golpes_por_punto:
            golpes_por_punto.append(golpes[0])
        golpes[0] = 0
        _reiniciar_pudo()
        r = orig_preparar(self)
        for p in self.jugadores:
            if p.en_saque:
                servidor['eq'] = p.idx % 2
                break
        return r

    def posicionar_instr(self, dt, partido, b):
        # solo con la pelota claramente dentro del campo del jugador y a
        # altura golpeable: es cuando tiene que estar encima
        if b.z * self.lado > 1.2 and 0.0 <= b.y <= 1.8:
            stats['n'] += 1
            d = ((b.x - self.x) ** 2 + (b.z - self.z) ** 2) ** 0.5
            stats['dist'] += d
            if d < 1.0:
                stats['cerca'] += 1
            if d < 2.2:
                stats['alcanzable'] += 1
        return orig_posicionar(self, dt, partido, b)

    M.Partido.golpear = golpear_instr
    M.Partido.preparar_saque = preparar_instr
    P.Player.ai_posicionar = posicionar_instr
    M.Partido._al_rebotar = al_rebotar_instr

    marcadores = []
    for sem in range(n_partidos):
        p = M.Partido(n_humanos=0, dobles=False, sets_a_ganar=999,
                      semilla=1000 + sem)
        f = 0
        nlog = 0
        while f < max_frames and p.ganador is None:
            p.update(dt)
            f += 1
            # durante el rally, apuntar por jugador los frames en los que
            # MECANICAMENTE podia golpear (para separar "no llego" de
            # "llego y no le pegaron")
            if p.estado == M.Estado.RALLY:
                bph = p.ball.ball
                for pl in p.jugadores:
                    if pl.dive_t > 0 and prev_dive[pl.idx] <= 0:
                        buceos[pl.idx] += 1
                        dives_tot[pl.idx] += 1
                        pend[pl.idx] = True
                        buceo_info[pl.idx].append(
                            (round(((bph.x - pl.x) ** 2
                                    + (bph.z - pl.z) ** 2) ** 0.5, 2),
                             round(bph.y, 2), round(bph.vz, 1)))
                    if (pl.swing_t > prev_swing[pl.idx] + 0.1
                            and pend[pl.idx]):
                        dives_pego[pl.idx] += 1
                        pend[pl.idx] = False
                    if pl.dive_t <= 0 and prev_dive[pl.idx] > 0:
                        if pend[pl.idx]:
                            dives_fallo[pl.idx] += 1
                            pend[pl.idx] = False
                    prev_dive[pl.idx] = pl.dive_t
                    prev_swing[pl.idx] = pl.swing_t
                    if not (0.55 <= bph.y <= 1.75
                            and bph.z * pl.lado > -0.5):
                        continue
                    d = ((bph.x - pl.x) ** 2 + (bph.z - pl.z) ** 2) ** 0.5
                    if d < dmin[pl.idx]:
                        dmin[pl.idx] = d
                        donde_dmin[pl.idx] = (bph.x, bph.z, pl.x, pl.z)
                    # alcance nominal segun estado (alcance_efectivo da 0
                    # caido y escondia el caso "llego pero estaba en el suelo")
                    alc = (P.ALCANCE_BUCEO if pl.dive_t > 0
                           else P.ALCANCE_RAQUETA) + P.RADIO_CUERPO
                    if d <= alc:
                        if pl.caido > 0:
                            pudo_caido[pl.idx] += 1
                        elif pl.swing_t > 0:
                            pudo_swing[pl.idx] += 1
                        elif pl.dive_t > 0:
                            pudo_dive[pl.idx] += 1
                        else:
                            pudo[pl.idx] += 1
            if len(marcos) < 3:
                bph = p.ball.ball
                fila = [p.estado, round(bph.x, 1), round(bph.z, 1),
                        round(bph.y, 2), round(bph.vz, 1)]
                for pl in p.jugadores:
                    o = getattr(pl, '_obj', None)
                    fila += [round(pl.x, 1), round(pl.z, 1),
                             (round(o[0], 1), round(o[1], 1)) if o else None]
                traza.append(fila)
            # cada linea de log con " -> equipo N" es UN punto acabado
            while len(p.log) > nlog:
                linea = p.log[nlog]
                nlog += 1
                if ' -> equipo ' not in linea:
                    continue
                gan = int(linea.split(' -> equipo ')[1])
                b = p.ball.ball
                marcos.append({
                    'call': linea.split(' -> ')[0],
                    'gan': gan,
                    'serv': servidor['eq'],
                    'ult': ultimo['i'],
                    'ball': (b.x, b.z, b.y),
                    'rebotes': (list(rastros[ultimo['i']['r0']:])
                                if ultimo['i'] else []),
                    'pudo': list(pudo),
                    'pudo_swing': list(pudo_swing),
                    'pudo_caido': list(pudo_caido),
                    'pudo_dive': list(pudo_dive),
                    'buceos': list(buceos),
                    'buceo_info': [list(v) for v in buceo_info],
                    'dmin': list(dmin),
                    'dm': list(donde_dmin),
                    'reb1': dict(en_reb1),
                    'traza': list(traza),
                })
                traza.clear()
                # "punto -> equipo N" (sin llamada) = doble rebote; el resto
                # son las 27 llamadas del ROM
                causas['llamada: ' + linea.split(' -> ')[0]] += 1
        marcadores.append(tuple(e.puntos_set for e in p.equipos))

    M.Partido.golpear = orig_golpear
    M.Partido.preparar_saque = orig_preparar
    P.Player.ai_posicionar = orig_posicionar
    M.Partido._al_rebotar = orig_al_rebotar

    print(f'partidos: {n_partidos}')
    print(f'marcadores: {marcadores}')
    print(f'puntos contados: {len(marcos)}')
    print()
    print('=== por que terminan los puntos ===')
    tot = max(1, sum(causas.values()))
    for k, v in causas.most_common(12):
        print(f'  {v:5d}  ({100*v/tot:4.1f}%)  {k}')

    # ---------------------------------------------------------------- saca
    con_srv = [m for m in marcos if m['serv'] is not None]
    if con_srv:
        g = sum(1 for m in con_srv if m['gan'] == m['serv'])
        print()
        print('=== sacador contra receptor ===')
        print(f'  el sacador gana {g} de {len(con_srv)} puntos '
              f'({100*g/len(con_srv):.1f}%)   [tenis real: 55-60%]')

    # ------------------------------------- ¿el PRIMER rebote entraba?
    print()
    print('=== rebotes del golpe que acabo el punto ===')
    for clave, _n in causas.most_common(6):
        call = clave.removeprefix('llamada: ')
        ms = [m for m in marcos if m['call'] == call and m.get('rebotes')]
        if not ms:
            continue
        d1 = []       # z del PRIMER rebote, normalizada al lado del golpe
        dentro1 = 0
        nr = Counter()
        for m in ms:
            r = m['rebotes']
            nr[len(r)] += 1
            _, x1, z1 = r[0]
            d1.append(z1)
            if abs(z1) <= 11.888 and abs(x1) <= 4.115:
                dentro1 += 1
        d1.sort()
        print(f'  {call}   n={len(ms)}')
        print(f'    1er rebote DENTRO en {100*dentro1/len(ms):.0f}%  '
              f'(z mediana {d1[len(d1)//2]:+.1f} m)  '
              f'| rebotes por vuelo: {dict(sorted(nr.items()))}')

    # ------------------- ¿podia el que debia devolver haberle devuelto?
    print()
    print('=== el que debia devolver: ¿llego o no llego? ===')
    ms = [m for m in marcos if m['call'] == 'punto' and m['ult']
          and m['ult']['n'] >= 2]
    if ms:
        fallos = [1 - m['ult']['eq'] for m in ms]   # individual: idx 0/1
        pudo_f = [m['pudo'][i] for m, i in zip(ms, fallos)]
        dmin_f = [m['dmin'][i] for m, i in zip(ms, fallos)]
        con_pudo = sum(1 for v in pudo_f if v > 0)
        d_ok = [d for d in dmin_f if d < 90.0]
        d_ok.sort()
        pudo_f_s = sorted(pudo_f)
        print(f'  puntos con 2+ golpes y doble rebote: {len(ms)}')
        print(f'  con al menos 1 frame en alcance mecánico: '
              f'{con_pudo} ({100*con_pudo/len(ms):.0f}%)')
        print(f'  frames en alcance (de quien no devolvio): '
              f'mediana={pudo_f_s[len(pudo_f_s)//2]}  '
              f'max={pudo_f_s[-1]}')
        # ¿estaba bloqueado justo cuando llegaba?
        for clave, etiqueta in (('pudo_swing', 'en swing'),
                                ('pudo_caido', 'caido (tras buceo)'),
                                ('pudo_dive', 'buceando')):
            vals = [m[clave][i] for m, i in zip(ms, fallos)]
            con = sum(1 for v in vals if v > 0)
            print(f'  frames en alcance pero {etiqueta}: '
                  f'{con} puntos ({100*con/len(ms):.0f}%), '
                  f'max {max(vals)}')
        # buceos
        bus = [m['buceos'][i] for m, i in zip(ms, fallos)]
        con_b = sum(1 for v in bus if v > 0)
        infos = [t for m, i in zip(ms, fallos)
                 for t in m['buceo_info'][i]]
        print(f'  el que fallo BUCEO en {con_b}/{len(ms)} puntos '
              f'({100*con_b/len(ms):.0f}%), total {sum(bus)} buceos')
        if infos:
            infos.sort()
            print('  buceos (dist_al_bucear, altura, vz) mediana:',
                  infos[len(infos) // 2], ' muestra:', infos[:6])
        # exito GLOBAL del buceo (todos los jugadores, no solo el que fallo)
        tot_b = sum(dives_tot)
        if tot_b:
            print(f'  BUCEOS en total: {tot_b}  pegaron: '
                  f'{sum(dives_pego)} ({100*sum(dives_pego)/tot_b:.0f}%)  '
                  f'fallaron: {sum(dives_fallo)}')
        if d_ok:
            print(f'  distancia minima al balon estando golpeable: '
                  f'mediana={d_ok[len(d_ok)//2]:.2f} m  '
                  f'p25={d_ok[len(d_ok)//4]:.2f}  '
                  f'(alcance fisico ~1.73 m)')
        # ¿DONDE estaban? rebote 1 vs posicion y objetivo del defensor,
        # y la separacion en el punto de mas cercania
        detras, obj_vs_reb, gz, gx = [], [], [], []
        for m, i in zip(ms, fallos):
            lado = 1 if i == 0 else -1
            r1 = m.get('reb1', {}).get(i)
            reb = m.get('rebotes', [])
            if r1 and reb:
                _, bx1, bz1 = reb[0]
                detras.append(r1[1] * lado - bz1 * lado)
                ox, oz = r1[2][0], r1[2][1]
                if abs(oz) < 50:
                    obj_vs_reb.append(oz * lado - bz1 * lado)
            dm = m['dm'][i] if m.get('dm') else None
            if dm:
                bx, bz, px, pz = dm
                gx.append(bx - px)
                gz.append(bz * lado - pz * lado)
        def _med(v):
            v = sorted(v)
            return v[len(v) // 2] if v else float('nan')
        print(f'  defensor MAS PROFUNDO que el rebote 1: '
              f'{sum(1 for v in detras if v > 0)}/{len(detras)}  '
              f'(mediana { _med(detras):+.2f} m = el balon le cae ENFRENTE)')
        if obj_vs_reb:
            print(f'  objetivo _obj vs rebote 1 (su lado): '
                  f'mediana { _med(obj_vs_reb):+.2f} m  '
                  f'[{len(obj_vs_reb)} con objetivo]')
        if gz:
            print(f'  hueco en el punto mas cercano: '
                  f'z { _med(gz):+.2f} m (positivo = balon mas PROFUNDO '
                  f'que el)  x { _med(gx):+.2f} m')
        # traza frame a frame del primer punto de este tipo
        tr = next((m.get('traza') for m in ms if m.get('traza')), None)
        if tr:
            print('  --- traza (1 de cada 5 frames): estado bal(x,z,y,vz) '
                  '| j0 (x,z,obj) | j1 (x,z,obj) ---')
            for k in range(0, len(tr), 5):
                e, bx, bz, by, bvz, x0, z0, o0, x1, z1, o1 = tr[k]
                print(f'    f{k:4d} e{e}  bal({bx:6.1f},{bz:6.1f},'
                      f'{by:4.2f},{bvz:6.1f})  '
                      f'j0({x0:5.1f},{z0:6.1f},{o0})  '
                      f'j1({x1:5.1f},{z1:6.1f},{o1})')
    print()
    print('=== el ULTIMO golpe de cada punto, por llamada ===')
    for clave, _n in causas.most_common(6):
        call = clave.removeprefix('llamada: ')
        ms = [m for m in marcos if m['call'] == call and m['ult']]
        if not ms:
            continue
        fams = Counter(m['ult']['fam'] for m in ms)
        sp = sorted(m['ult']['sp'] for m in ms)
        dist = sorted(m['ult']['dist'] for m in ms)
        alt = sorted(m['ult']['y'] for m in ms)
        ns = Counter(m['ult']['n'] for m in ms)
        rec = sum(1 for m in ms if m['serv'] is not None
                  and m['ult']['eq'] != m['serv'])
        print(f'  {call}   n={len(ms)}')
        print(f'    golpe numero: {dict(sorted(ns.items()))}')
        print(f'    pego el receptor en {100*rec/max(1,len(ms)):.0f}% '
              f'(si servia su rival) '
              f'| familias: {", ".join(f"{k} {v}" for k, v in fams.most_common(3))}')
        print(f'    velocidad tras el golpe: p25={sp[len(sp)//4]:.1f}  '
              f'mediana={sp[len(sp)//2]:.1f}  p75={sp[3*len(sp)//4]:.1f} m/s')
        print(f'    contacto: distancia mediana={dist[len(dist)//2]:.2f} m  '
              f'altura mediana={alt[len(alt)//2]:.2f} m  '
              f'con {sorted(set(m["ult"]["reb"] for m in ms))} rebote(s)')
        # ¿largo o ancho? posicion de la pelota al llamar el arbitro
        largo = sum(1 for m in ms if abs(m['ball'][1]) > 11.9)
        ancho = sum(1 for m in ms if abs(m['ball'][0]) > 4.12)
        print(f'    al llamar: fuera por LARGO {largo} ({100*largo/len(ms):.0f}%)'
              f'  por ANCHO {ancho} ({100*ancho/len(ms):.0f}%)  '
              f'z_mediana={sorted(m["ball"][1] for m in ms)[len(ms)//2]:+.1f} m  '
              f'x_mediana={sorted(m["ball"][0] for m in ms)[len(ms)//2]:+.1f} m')
        # contacto y sobrepaso: a que distancia de la red se pega y cuanto
        # se pasa la pelota de la linea de fondo
        czn = sorted(abs(m['ult']['cz']) for m in ms)
        pasa = sorted(abs(m['ball'][1]) - 11.888 for m in ms)
        print(f'    contacto a |z|={czn[len(czn)//2]:.1f} m de la red '
              f'(p25={czn[len(czn)//4]:.1f} p75={czn[3*len(czn)//4]:.1f})  '
              f'| vz familia mediana='
              f'{sorted(m["ult"]["vz"] for m in ms)[len(ms)//2]:+.1f} m/s  '
              f'| se paso de fondo {pasa[len(pasa)//2]:+.1f} m (mediana)')

    print()
    print('=== golpes por punto ===')
    g = [x for x in golpes_por_punto]
    if g:
        h = Counter(g)
        print(f'  n={len(g)}  media={sum(g)/len(g):.2f}')
        for k in sorted(h):
            print(f'    {k:3d} golpes: {h[k]:5d} puntos  '
                  f'{"#" * max(1, int(50 * h[k] / max(h.values())))}')
    print()
    print('=== la IA con la pelota en SU campo y a altura golpeable ===')
    n = max(1, stats['n'])
    print(f'  frames relevantes: {stats["n"]}')
    print(f'  distancia media: {stats["dist"]/n:.2f} m')
    print(f'  a menos de 1.0 m: {100*stats["cerca"]/n:.1f}%')
    print(f'  a menos de 2.2 m (alcanzable): '
          f'{100*stats["alcanzable"]/n:.1f}%')


if __name__ == '__main__':
    jugar(int(sys.argv[1]) if len(sys.argv) > 1 else 6)

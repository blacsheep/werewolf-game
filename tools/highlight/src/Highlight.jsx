import {AbsoluteFill, Html5Audio, interpolate, random, spring, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';

const FONT = '"Noto Sans CJK SC","Noto Sans SC","PingFang SC","Microsoft YaHei",sans-serif';
const C = {
  ink: '#f6f2e8', muted: '#b4b8c6', faint: '#6f7489', wolf: '#ef5350', god: '#f6b93b',
  villager: '#5ba3f5', private: '#a78bfa', gold: '#f7c948', speech: '#fbf8f1', speechInk: '#1d2030',
};
const CAMP = {狼人: C.wolf, 村民: C.villager, 预言家: C.god, 女巫: C.god, 猎人: C.god, 守卫: C.god};
const CAUSE = {knife: '刀杀', poison: '毒杀', exile: '放逐', shot: '枪杀'};
// Same hash as the web replay, so a provider keeps its avatar colour.
const PALETTE = ['#5b6ee1', '#e0663d', '#2f9e78', '#c2489a', '#d9a21b', '#3a8fd0', '#8a5cd6', '#c94c4c'];
const providerColor = (p) => {
  const key = p.provider !== '未知' ? p.provider : p.model;
  let h = 0;
  for (const ch of key) h = (h * 31 + ch.codePointAt(0)) >>> 0;
  return PALETTE[h % PALETTE.length];
};
const SKY = {night: ['#070b1d', '#141a3d', '#2a2456'], day: ['#6aa6d8', '#a9cbe6', '#f1d9b0']};
const HILL = {night: ['#0b0f24', '#10152e'], day: ['#5b7a4a', '#4a5d3c']};

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'};
const hex = (c) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16));
const mix = (a, b, k) => `rgb(${hex(a).map((v, i) => Math.round(v + (hex(b)[i] - v) * k)).join(',')})`;
const isNight = (clip) => !!clip && clip.phase_label.includes('夜') && !clip.state.winner;

const COL = {left: 40, right: 1440, width: 440, top: 140, height: 136, gap: 14};
const seatBox = (i) => ({
  left: i < 6 ? COL.left : COL.right,
  top: COL.top + (i % 6) * (COL.height + COL.gap),
  mirror: i >= 6,
});

function Sky({nightness, frame}) {
  const [t, m, l] = SKY.night.map((n, i) => mix(SKY.day[i], n, nightness));
  return (
    <AbsoluteFill style={{background: `linear-gradient(${t}, ${m} 55%, ${l})`}}>
      {Array.from({length: 140}, (_, i) => {
        const twinkle = 0.55 + 0.45 * Math.sin(frame / 12 + random(`p${i}`) * 6.28);
        return (
          <div key={i} style={{
            position: 'absolute', left: random(`x${i}`) * 1920, top: random(`y${i}`) * 640,
            width: random(`s${i}`) > 0.85 ? 3 : 2, height: random(`s${i}`) > 0.85 ? 3 : 2,
            borderRadius: 2, background: '#cfd6ff', opacity: nightness * twinkle * 0.8,
          }} />
        );
      })}
      <svg viewBox="0 0 1440 400" preserveAspectRatio="none"
           style={{position: 'absolute', left: 0, bottom: 0, width: '100%', height: 420}}>
        <path fill={mix(HILL.day[0], HILL.night[0], nightness)}
              d="M0 260 C180 200 300 230 430 205 C560 180 640 240 780 220 C920 200 1040 160 1180 190 C1300 215 1380 200 1440 210 L1440 400 L0 400Z" />
        {[[60, 70, 50], [150, 44, 36], [1240, 76, 54], [1340, 50, 40]].map(([x, w, h]) => (
          <g key={x} fill={mix(HILL.day[1], HILL.night[1], nightness)}>
            <rect x={x} y={250 - h} width={w} height={h + 150} />
            <polygon points={`${x - 8},${250 - h} ${x + w / 2},${250 - h - w * 0.45} ${x + w + 8},${250 - h}`} />
            <rect x={x + w / 2 - 6} y={262 - h} width={12} height={12}
                  fill={nightness > 0.5 ? 'rgba(247,201,72,.55)' : 'rgba(255,255,255,.25)'} />
          </g>
        ))}
      </svg>
    </AbsoluteFill>
  );
}

function Pill({label, color, filled, size = 20}) {
  return (
    <span style={{
      display: 'inline-flex', alignItems: 'center', height: size + 18, padding: '0 16px', borderRadius: 999,
      border: `2px solid ${color}`, color: filled ? '#141414' : color, background: filled ? color : 'rgba(10,13,28,.55)',
      fontSize: size, fontWeight: 700, whiteSpace: 'nowrap',
    }}>{label}</span>
  );
}

function Header({data, clip, state, nightness}) {
  const living = data.players.filter((p) => state.alive.includes(p.id));
  const counts = [
    ['狼', C.wolf, living.filter((p) => p.role === '狼人').length],
    ['神', C.god, living.filter((p) => !['狼人', '村民'].includes(p.role)).length],
    ['民', C.villager, living.filter((p) => p.role === '村民').length],
  ];
  return (
    <>
      <div style={{position: 'absolute', left: 48, top: 30, display: 'flex', alignItems: 'baseline', gap: 18,
                   textShadow: '0 2px 10px rgba(0,0,0,.5)'}}>
        <span style={{fontSize: 40, fontWeight: 800, color: C.ink}}>AI 狼人杀</span>
        <span style={{fontSize: 20, color: C.ink, opacity: 0.85}}>{data.game_id.toUpperCase()} · 12 人预女猎守 · 上帝视角</span>
      </div>
      {clip && (
        <div style={{position: 'absolute', left: 0, right: 0, top: 22, display: 'flex', justifyContent: 'center'}}>
          <div style={{display: 'flex', alignItems: 'center', gap: 14, padding: '10px 30px', borderRadius: 999,
                       background: 'rgba(10,13,28,.72)', border: '1px solid rgba(255,255,255,.12)',
                       fontSize: 30, fontWeight: 800, color: C.ink}}>
            <span style={{width: 26, height: 26, borderRadius: 13, display: 'inline-block',
                          background: nightness > 0.5 ? 'transparent' : '#ffcf6b',
                          boxShadow: nightness > 0.5 ? 'inset -8px -4px 0 0 #dfe4ff' : '0 0 14px #ffcf6b'}} />
            {clip.phase_label}
          </div>
        </div>
      )}
      <div style={{position: 'absolute', right: 48, top: 32, display: 'flex', gap: 10}}>
        {counts.map(([l, c, n]) => <Pill key={l} label={`${l} ${n}`} color={c} />)}
      </div>
    </>
  );
}

function Seat({player, index, state, prev, clip, frame, fps, appear}) {
  const {left, top, mirror} = seatBox(index);
  const enter = clip ? frame - clip.start * fps : 0;
  const dead = !state.alive.includes(player.id);
  const newlyDead = dead && prev.alive.includes(player.id);
  const death = newlyDead ? spring({frame: enter, fps, config: {damping: 14}}) : dead ? 1 : 0;
  const active = clip && clip.speaker === player.id;
  const lift = active ? spring({frame: enter, fps, config: {damping: 12}}) : 0;
  const sheriff = state.sheriff === player.id;
  const badge = sheriff && prev.sheriff !== player.id ? spring({frame: enter - 6, fps, config: {damping: 9}}) : sheriff ? 1 : 0;
  const candidate = (state.candidates || []).includes(player.id);
  const cause = CAUSE[(state.deaths || {})[player.id]] || '出局';
  const camp = CAMP[player.role];
  const row = mirror ? 'row-reverse' : 'row';
  return (
    <div style={{
      position: 'absolute', left, top, width: COL.width, height: COL.height, borderRadius: 22,
      display: 'flex', flexDirection: row, alignItems: 'center', gap: 18, padding: '0 22px', boxSizing: 'border-box',
      background: `rgba(${Math.round(10 + 82 * death)},${Math.round(13 + 84 * death)},${Math.round(28 + 84 * death)},${0.8 + 0.12 * death})`,
      border: active ? `3px solid ${C.ink}` : '1px solid rgba(255,255,255,.12)',
      boxShadow: active ? `0 0 ${30 + 20 * lift}px ${camp}` : '0 8px 24px rgba(0,0,0,.25)',
      transform: `scale(${1 + 0.05 * lift})`, opacity: appear,
    }}>
      <div style={{width: 54, textAlign: 'center', fontSize: 50, fontWeight: 800, color: death > 0.5 ? '#b4b8c4' : camp}}>{player.number}</div>
      <div style={{position: 'relative', width: 70, height: 70, borderRadius: 16, flex: 'none', display: 'grid', placeItems: 'center',
                   background: death > 0.5 ? '#8a8f9c' : providerColor(player), color: '#fff', fontSize: 34, fontWeight: 800}}>
        {(player.model || '?')[0].toUpperCase()}
        {death > 0 && (
          <div style={{position: 'absolute', left: 6, top: 32, height: 6, borderRadius: 3, background: C.wolf,
                       width: 58 * death, transform: 'rotate(-38deg)', transformOrigin: 'left center'}} />
        )}
      </div>
      <div style={{flex: 1, display: 'flex', flexDirection: 'column', gap: 4, textAlign: mirror ? 'right' : 'left',
                   color: death > 0.5 ? '#c4c8d2' : C.ink}}>
        <div style={{fontSize: 26, fontWeight: 800}}>{player.number} 号</div>
        <div style={{fontSize: 19, color: death > 0.5 ? '#b4b8c4' : C.muted}}>{player.model_label}</div>
        <div style={{fontSize: 22, fontWeight: 800, color: death > 0.5 ? '#c4c8d2' : camp}}>{player.role}</div>
      </div>
      <div style={{display: 'flex', flexDirection: 'column', gap: 8, alignItems: mirror ? 'flex-start' : 'flex-end'}}>
        {badge > 0 && <div style={{transform: `scale(${badge})`}}><Pill label="警徽" color={C.gold} filled size={18} /></div>}
        {candidate && !sheriff && !dead && <Pill label="警上" color={C.gold} size={18} />}
        {death > 0 && (
          <div style={{transform: `scale(${interpolate(death, [0, 1], [2.2, 1])}) rotate(${mirror ? 6 : -6}deg)`, opacity: death}}>
            <Pill label={cause} color={newlyDead ? C.wolf : '#d5d8e0'} size={20} />
          </div>
        )}
      </div>
    </div>
  );
}

function Stage({data, clip, frame, fps}) {
  const player = data.players.find((p) => p.id === clip.speaker);
  const name = player ? clip.speaker_name : clip.speaker === 'god' ? '主持人' : '旁白';
  const color = player ? CAMP[player.role] : clip.speaker === 'god' ? C.gold : C.muted;
  const channel = clip.channel === 'public' ? ['公开', '#9aa2b8', false]
    : clip.channel === 'wolves' ? ['狼队夜聊', C.wolf, true] : ['私密', C.private, true];
  const enter = frame - clip.start * fps;
  const rise = spring({frame: enter, fps, config: {damping: 16}});
  const note = spring({frame: enter - 14, fps, config: {damping: 12}});
  const spoken = Math.max(0.3, clip.end - clip.start - 0.15);
  const shown = Math.round(clip.text.length * interpolate(frame / fps - clip.start, [0, spoken], [0, 1], clamp));
  return (
    <>
      <div style={{position: 'absolute', left: 520, width: 880, top: 160, display: 'flex', flexDirection: 'column',
                   alignItems: 'center', gap: 18, opacity: rise, transform: `translateY(${(1 - rise) * 24}px)`}}>
        <div style={{fontSize: 76, fontWeight: 900, color: C.ink, textShadow: '0 4px 18px rgba(0,0,0,.55)'}}>{name}</div>
        <div style={{display: 'flex', gap: 12}}>
          {player && <Pill label={player.role} color={color} />}
          {player && <Pill label={player.model_label} color="#c9ccd6" />}
          <Pill label={channel[0]} color={channel[1]} filled={channel[2]} />
        </div>
        {clip.note && (
          <div style={{
            marginTop: 26, padding: '14px 34px', borderRadius: 16, background: 'rgba(10,13,28,.78)',
            border: `2px solid ${C.gold}`, color: C.gold, fontSize: 40, fontWeight: 800,
            boxShadow: '0 10px 30px rgba(0,0,0,.35)',
            opacity: note, transform: `scale(${0.85 + 0.15 * note})`,
          }}>{clip.note}</div>
        )}
      </div>
      <div style={{position: 'absolute', left: 520, width: 880, bottom: 54, borderRadius: 28, background: C.speech,
                   padding: '30px 40px 34px', boxSizing: 'border-box', boxShadow: '0 20px 60px rgba(0,0,0,.45)',
                   borderLeft: `8px solid ${clip.channel === 'public' ? color : channel[1]}`,
                   opacity: rise, transform: `translateY(${(1 - rise) * 40}px)`}}>
        <div style={{fontSize: 22, fontWeight: 800, color: C.speechInk, marginBottom: 12}}>
          {name}<span style={{fontWeight: 400, color: '#767a88', marginLeft: 12}}>{channel[0]}</span>
        </div>
        <div style={{fontSize: 42, lineHeight: 1.55, color: C.speechInk, fontWeight: 500}}>
          {clip.text.slice(0, shown)}<span style={{opacity: 0.22}}>{clip.text.slice(shown)}{clip.cut ? '……' : ''}</span>
        </div>
      </div>
    </>
  );
}

function Intro({data, frame, fps}) {
  const fade = interpolate(frame, [fps * 2.4, fps * 3], [1, 0], clamp);
  const pop = spring({frame: frame - 4, fps, config: {damping: 12}});
  return (
    <AbsoluteFill style={{background: `rgba(5,7,18,${0.72 * fade})`, display: 'flex', flexDirection: 'column',
                          alignItems: 'center', justifyContent: 'center', gap: 26, opacity: fade}}>
      <div style={{fontSize: 140, fontWeight: 900, color: C.ink, transform: `scale(${0.8 + 0.2 * pop})`,
                   textShadow: '0 8px 40px rgba(239,83,80,.45)'}}>AI 狼人杀</div>
      <div style={{fontSize: 44, fontWeight: 700, color: C.gold, opacity: pop}}>{data.title}</div>
      <div style={{fontSize: 28, color: C.muted, opacity: pop}}>12 个 AI 同桌 · 预女猎守 · {data.game_id.toUpperCase()}</div>
    </AbsoluteFill>
  );
}

function Outro({data, frame, fps}) {
  const enter = frame - data.outro_start * fps;
  const pop = spring({frame: enter, fps, config: {damping: 11}});
  const good = data.winner === 'good';
  const models = [...new Set(data.players.map((p) => p.model_label))].join('、');
  return (
    <AbsoluteFill style={{background: `rgba(5,7,18,${0.7 * pop})`, display: 'flex', flexDirection: 'column',
                          alignItems: 'center', justifyContent: 'center', gap: 28}}>
      <div style={{fontSize: 130, fontWeight: 900, color: good ? C.villager : C.wolf, transform: `scale(${0.6 + 0.4 * pop})`,
                   opacity: pop, textShadow: '0 10px 50px rgba(0,0,0,.6)'}}>{good ? '好人阵营获胜' : '狼人阵营获胜'}</div>
      <div style={{fontSize: 32, color: C.ink, opacity: pop}}>12 个座位都由 {models} 扮演 · 用 agt 编排</div>
      <div style={{fontSize: 26, color: C.muted, opacity: pop}}>github.com/blacsheep/werewolf-game</div>
    </AbsoluteFill>
  );
}

export const Highlight = ({data}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  if (!data) return null;
  const t = frame / fps;
  const initial = {alive: data.players.map((p) => p.id), sheriff: null, winner: null, deaths: {}, candidates: []};
  const index = data.clips.findLastIndex((c) => c.start <= t);
  const clip = index >= 0 ? data.clips[index] : null;
  const before = index > 0 ? data.clips[index - 1] : null;
  const state = clip ? clip.state : initial;
  const prev = before ? before.state : initial;
  const enter = clip ? frame - clip.start * fps : 0;
  const nightness = interpolate(enter, [0, 18], [Number(before ? isNight(before) : true), Number(clip ? isNight(clip) : true)], clamp);
  const wolves = clip && clip.channel === 'wolves' ? interpolate(enter, [0, 12], [0, 1], clamp) : 0;
  return (
    <AbsoluteFill style={{fontFamily: FONT, overflow: 'hidden'}}>
      <Html5Audio src={staticFile('highlight.mp3')} />
      <Sky nightness={nightness} frame={frame} />
      {wolves > 0 && <AbsoluteFill style={{background: `radial-gradient(ellipse at center, transparent 45%, rgba(190,20,30,${0.45 * wolves}))`}} />}
      <Header data={data} clip={clip} state={state} nightness={nightness} />
      {data.players.map((p, i) => (
        <Seat key={p.id} player={p} index={i} state={state} prev={prev} clip={clip} frame={frame} fps={fps}
              appear={spring({frame: frame - 8 - i * 3, fps, config: {damping: 18}})} />
      ))}
      {clip && t < data.outro_start && <Stage data={data} clip={clip} frame={frame} fps={fps} />}
      {t < data.intro && <Intro data={data} frame={frame} fps={fps} />}
      {t >= data.outro_start && <Outro data={data} frame={frame} fps={fps} />}
    </AbsoluteFill>
  );
};

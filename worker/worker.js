// 디스코드 "/전투정보실" 명령에 답하는 Cloudflare Worker (호드 전령)
//
// 누가 명령을 칠 때만 잠깐 깨어나서, GitHub Pages 에 올라간 오늘 아침 카드 그림과
// "내 아이템 보기" 링크로 답한다. 전투정보실은 여기서 읽지 않는다 (아침 실행이 읽은 것을 씀).
//
// Cloudflare 설정 (Settings → Variables and Secrets)
//   DISCORD_PUBLIC_KEY  디스코드 개발자 페이지 General Information 의 PUBLIC KEY
//   PAGES_URL           (선택) 기본값 https://enbywes.github.io/wow-daily

const CLASS_COLOR = {
  WARRIOR: 0xC69B6D, PALADIN: 0xF48CBA, HUNTER: 0xAAD372, ROGUE: 0xFFF468,
  PRIEST: 0xFFFFFF, SHAMAN: 0x0070DD, MAGE: 0x3FC7EB, WARLOCK: 0x8788EE, DRUID: 0xFF7C0A,
};

function hexToBytes(hex) {
  const out = new Uint8Array(hex.length / 2);
  for (let i = 0; i < out.length; i++) out[i] = parseInt(hex.substr(i * 2, 2), 16);
  return out;
}

async function verify(request, body, publicKey) {
  const sig = request.headers.get("X-Signature-Ed25519");
  const ts = request.headers.get("X-Signature-Timestamp");
  if (!sig || !ts || !publicKey) return false;
  try {
    const key = await crypto.subtle.importKey("raw", hexToBytes(publicKey.trim()), { name: "Ed25519" }, false, ["verify"]);
    return await crypto.subtle.verify("Ed25519", key, hexToBytes(sig), new TextEncoder().encode(ts + body));
  } catch {
    return false;
  }
}

const json = (obj, status = 200) =>
  new Response(JSON.stringify(obj), { status, headers: { "Content-Type": "application/json" } });

const norm = (s) => (s || "").toLowerCase().replace(/[\s-]/g, "");

async function answer(base, wanted) {
  let index;
  try {
    const r = await fetch(`${base}/cards/index.json`, { cf: { cacheTtl: 300 } });
    if (!r.ok) throw new Error(r.status);
    index = await r.json();
  } catch {
    return { content: "⚠️ 아직 오늘 카드가 없어요. 아침 보고가 한 번 올라간 뒤에 다시 불러 주세요.", flags: 64 };
  }
  let chars = index.characters || [];
  if (wanted) {
    const w = norm(wanted);
    chars = chars.filter((c) => norm(c.slug) === w || norm(c.name) === w || norm(c.slug).startsWith(w));
    if (!chars.length) return { content: `⚠️ '${wanted}' 캐릭터를 못 찾았어요.`, flags: 64 };
  }
  const v = (index.date || "").replace(/-/g, "");
  const embeds = chars.slice(0, 10).map((c) => {
    let desc = `**${c.level}레벨**\n🔗 [전투정보실에서 보기](${c.armory})`;
    if (c.gear) desc += `\n🧰 [내 아이템 보기](${base}/${encodeURIComponent(c.gear)})`;
    const e = { title: c.name, url: c.armory, color: CLASS_COLOR[c.class_enum] || 0x888888, description: desc };
    if (c.card) e.image = { url: `${base}/${c.card}?v=${v}` };
    return e;
  });
  const [y, m, d] = (index.date || "").split("-");
  return { content: `📯 **호드 전령** 정찰 보고 (${Number(m)}월 ${Number(d)}일 ${index.time || "아침"} 기준)`, embeds };
}

export default {
  async fetch(request, env) {
    if (request.method !== "POST") return new Response("호드 전령이 깨어 있어요.", { status: 200 });
    const body = await request.text();
    if (!(await verify(request, body, env.DISCORD_PUBLIC_KEY))) return new Response("bad signature", { status: 401 });
    const i = JSON.parse(body);
    if (i.type === 1) return json({ type: 1 }); // 디스코드 연결 확인(PING)
    if (i.type === 2) {
      const base = (env.PAGES_URL || "https://enbywes.github.io/wow-daily").replace(/\/$/, "");
      const opt = (i.data.options || []).find((o) => o.name === "캐릭터");
      return json({ type: 4, data: await answer(base, opt && opt.value) });
    }
    return json({ type: 4, data: { content: "모르는 명령이에요.", flags: 64 } });
  },
};

// 디스코드 "/전투정보실", "/가이드" 명령에 답하는 Cloudflare Worker (호드 전령)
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
    const r = await fetch(`${base}/cards/index.json`, { cf: { cacheTtl: 60 } });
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
  // 디스코드가 그림을 오래 기억하지 않게, 카드를 새로 만들 때마다 주소가 바뀌게 한다
  const v = `${index.date || ""}${index.time || ""}`.replace(/[^0-9]/g, "");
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

async function loadGuides(base) {
  const r = await fetch(`${base}/guides/index.json`, { cf: { cacheTtl: 300 } });
  if (!r.ok) throw new Error(r.status);
  return await r.json();
}

const guideTitle = (g) => `${g.name}${g.side ? ` (${g.side})` : ""}`;
const guideLevels = (g) => (g.min ? `${g.min}~${g.max || ""}레벨` : g.levels ? `${g.levels}레벨` : "");
const guideUrl = (base, g) => `${base}/guides/${encodeURIComponent(g.file || g.id + ".html")}`;
const guideLine = (base, g) => {
  const extra = [guideLevels(g), g.bundles ? `묶음 ${g.bundles}개` : ""].filter(Boolean).join(" · ");
  return `🗺️ [${guideTitle(g)}](${guideUrl(base, g)})` + (extra ? ` · ${extra}` : "");
};
// 레벨 숫자를 치면 그 레벨에 맞는 지역들
const byLevel = (guides, lv) => guides.filter((g) => g.min && lv >= g.min - 2 && lv <= (g.max || g.min + 10));

// "/가이드 지역" : 지역 가이드 링크. 목록은 Pages 의 guides/index.json 을 읽어서, 가이드가 늘어도 코드는 그대로.
async function guideAnswer(base, wanted) {
  let guides;
  try {
    guides = await loadGuides(base);
  } catch {
    return { content: "⚠️ 가이드 목록을 아직 못 읽었어요. 잠시 뒤 다시 불러 주세요.", flags: 64 };
  }
  const all = () => guides.map((x) => guideLine(base, x)).join("\n");
  if (!wanted) return { content: "📯 **호드 전령** 지역 가이드 목록\n" + all() };
  const w = norm(wanted);
  if (/^\d+$/.test(w)) {
    const list = byLevel(guides, Number(w));
    if (!list.length) return { content: `⚠️ ${w}레벨에 맞는 가이드는 아직 없어요.\n` + all(), flags: 64 };
    return { content: `📯 **호드 전령** ${w}레벨 추천 지역\n` + list.map((x) => guideLine(base, x)).join("\n") };
  }
  const g = guides.find((x) => norm(x.id) === w) || guides.find((x) => norm(guideTitle(x)).includes(w) || w.includes(norm(x.name)));
  if (!g) return { content: `⚠️ '${wanted}' 가이드는 아직 없어요.\n` + all(), flags: 64 };
  return {
    content: `📯 **호드 전령** 지역 안내\n${guideLine(base, g)}`,
    components: [{ type: 1, components: [{ type: 2, style: 5, label: "지도 열기", url: guideUrl(base, g) }] }],
  };
}

async function guideChoices(base, typed) {
  try {
    const guides = await loadGuides(base);
    const w = norm(typed);
    const list = /^\d+$/.test(w) ? byLevel(guides, Number(w))
      : guides.filter((g) => !w || norm(guideTitle(g)).includes(w) || norm(g.id).includes(w));
    return list.slice(0, 25).map((g) => ({ name: `${guideTitle(g)} ${guideLevels(g)}`.trim().slice(0, 100), value: g.id }));
  } catch {
    return [];
  }
}

export default {
  async fetch(request, env) {
    if (request.method !== "POST") // 상태 확인용 (열쇠 값은 보여 주지 않음)
      return new Response(`호드 전령이 깨어 있어요. 디스코드 열쇠(DISCORD_PUBLIC_KEY): ${env.DISCORD_PUBLIC_KEY ? "있음" : "없음"}`,
        { status: 200, headers: { "Content-Type": "text/plain; charset=utf-8" } });
    const body = await request.text();
    if (!(await verify(request, body, env.DISCORD_PUBLIC_KEY))) return new Response("bad signature", { status: 401 });
    const i = JSON.parse(body);
    if (i.type === 1) return json({ type: 1 }); // 디스코드 연결 확인(PING)
    const base = (env.PAGES_URL || "https://enbywes.github.io/wow-daily").replace(/\/$/, "");
    const opts = (i.data && i.data.options) || [];
    if (i.type === 4 && i.data.name === "가이드") { // 글자를 칠 때마다 지역 후보 보여 주기
      const o = opts.find((x) => x.focused) || {};
      return json({ type: 8, data: { choices: await guideChoices(base, o.value) } });
    }
    if (i.type === 2 && i.data.name === "전문기술") {
      const url = `${base}/crafting.html`;
      return json({ type: 4, data: {
        content: `📯 **호드 전령** ⚒️ 전문기술\n대장기술·가죽세공·재봉술·기계공학·마법부여·연금술로 만들 만한 좋은 아이템을 레벨·능력치별로 모아 뒀어요.\n🔗 [전문기술 페이지 열기](${url})`,
        components: [{ type: 1, components: [{ type: 2, style: 5, label: "전문기술 열기", url }] }],
      } });
    }
    if (i.type === 2 && i.data.name === "도움말") {
      const g = await guideAnswer(base, "");
      const list = g.flags ? "" : "\n" + g.content.replace(/^.*\n/, "");
      return json({ type: 4, data: { content:
        "📯 **호드 전령** 명령어\n" +
        "• `/전투정보실` 친구들 캐릭터 카드 (캐릭터 칸에서 한 명만 고르기)\n" +
        "• `/가이드 듀로타` 지역 가이드와 지도 (레벨 숫자를 치면 맞는 지역)\n" +
        "• `/전문기술` 전문기술로 만들 좋은 아이템 페이지\n" +
        "• `/도움말` 이 안내" + (list ? "\n\n**지역 가이드**" + list : "") } });
    }
    if (i.type === 2 && i.data.name === "가이드") {
      const opt = opts.find((o) => o.name === "지역");
      return json({ type: 4, data: await guideAnswer(base, opt && opt.value) });
    }
    if (i.type === 2) {
      const opt = opts.find((o) => o.name === "캐릭터");
      return json({ type: 4, data: await answer(base, opt && opt.value) });
    }
    return json({ type: 4, data: { content: "모르는 명령이에요.", flags: 64 } });
  },
};

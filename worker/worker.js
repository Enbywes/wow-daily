// 디스코드 "/전투정보실", "/가이드" 명령에 답하는 Cloudflare Worker (호드 전령)
//
// 누가 명령을 칠 때만 잠깐 깨어난다.
// /전투정보실 은 누를 때마다 블리자드 공식 전투정보실(와우 포에버) 캐릭터 페이지를 그 자리에서 새로 읽어 답한다.
// 디스코드는 3초 안에 답을 바라므로 먼저 "생각 중"으로 답하고(지연 응답), 다 읽으면 그 글을 고쳐 넣는다.
// 전투정보실을 못 읽으면 한 시간마다 만든 카드 그림(GitHub Pages cards/)으로 대신 답한다.
//
// Cloudflare 설정 (Settings → Variables and Secrets)
//   DISCORD_PUBLIC_KEY  디스코드 개발자 페이지 General Information 의 PUBLIC KEY
//   PAGES_URL           (선택) 기본값 https://enbywes.github.io/wow-daily
//   GH_DISPATCH_TOKEN   (선택) 있으면 /전투정보실 때 GitHub Actions 가 그림 카드를 새로 만들어 글을 바꿈.
//                       GitHub Secrets 의 WORKER_GITHUB_TOKEN 을 '디스코드 봇 올리기'가 넣어 줌 (wow-daily Actions 쓰기 권한만)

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

const ARMORY = "https://worldofwarcraft.blizzard.com/ko-kr/forever/kr/armory/character/";
const RAW = "https://raw.githubusercontent.com/Enbywes/wow-daily/main";
const UA = "wow-daily-personal/0.1 (+github.com/Enbywes/wow-daily)";
// cards/index.json 을 못 읽을 때 쓰는 캐릭터 목록 (config.json 과 같게)
const DEFAULT_CHARS = ["주아란-야수", "honeyfist-warlock", "덕수리-노지미깡", "노랑-고래"];
// 직업별 특성 트리 순서 (wow_daily.py 와 같음)
const TREES = {
  HUNTER: ["beast", "marks", "surv"], WARLOCK: ["afflic", "demon", "destr"], DRUID: ["balance", "feral", "resto"],
  WARRIOR: ["arms", "fury", "prot"], MAGE: ["arcane", "fire", "frost"], PRIEST: ["discip", "holy", "shadow"],
  ROGUE: ["assass", "combat|outlaw", "subtl"], SHAMAN: ["elemen", "enhanc", "resto"], PALADIN: ["holy", "prot", "retri"],
};
const kst = (d) => new Date(d.getTime() + 9 * 3600e3); // getUTC* 로 읽으면 한국 시각
const kstDate = (d) => kst(d).toISOString().slice(0, 10);
const kstHM = (d) => kst(d).toISOString().slice(11, 16);
const num = (v, dg = 0) => v.toLocaleString("en-US", { minimumFractionDigits: dg, maximumFractionDigits: dg });

const norm = (s) => (s || "").toLowerCase().replace(/[\s-]/g, "");

// 전투정보실 캐릭터 페이지 한 장을 읽어 wow_daily.py fetch_character 와 같은 모양으로 만든다
async function fetchCharacter(slug) {
  const r = await fetch(ARMORY + encodeURIComponent(slug), {
    headers: { "User-Agent": UA, "Accept-Language": "ko-KR" }, cf: { cacheTtl: 0, cacheEverything: false },
  });
  if (!r.ok) throw new Error(`전투정보실 ${r.status}`);
  const html = await r.text();
  const mark = "var characterProfileInitialState = ";
  const a = html.indexOf(mark);
  if (a < 0) throw new Error("캐릭터 정보를 페이지에서 찾지 못함");
  let src = html.slice(a + mark.length, html.indexOf("</script>", a)).trim();
  if (src.endsWith(";")) src = src.slice(0, -1);
  const c = JSON.parse(src).character;
  const stats = {};
  for (const g of (c.stats && c.stats.groups) || [])
    for (const st of g.stats || []) {
      const v = st.value && st.value.value;
      if (typeof v === "number") stats[st.enum] = v;
    }
  for (const st of (c.stats && c.stats.overview) || []) {
    const v = st.value && st.value.value;
    if (typeof v === "number" && !(st.enum in stats)) stats[st.enum] = v;
  }
  const cls = c.class.enum;
  const specs = c.specs || [];
  const trees = TREES[cls];
  let points;
  if (trees) {
    const pts = [0, 0, 0];
    for (const sp of specs) {
      const key = `${sp.id || ""} ${sp.slug || ""}`;
      const i = trees.findIndex((t) => new RegExp(t).test(key));
      if (i >= 0) pts[i] = sp.spentPoints || 0;
    }
    points = pts.join("/");
  } else points = specs.map((sp) => sp.spentPoints || 0).join("/");
  const main = specs.length ? specs.reduce((x, y) => ((y.spentPoints || 0) > (x.spentPoints || 0) ? y : x)).name : "";
  const gear = c.gear || {};
  const media = c.media || {}, render = c.render || {};
  return {
    slug, name: `${c.name || ""} ${c.surname || ""}`.trim(), level: c.level,
    race: c.race.name, class: c.class.name, class_enum: cls, guild: (c.guild || {}).name,
    spec_points: points, main_spec: main,
    honor_kills: (((c.pvp || {}).honorableKills) || {}).value || 0,
    updated: (c.lastUpdatedTimestamp || {}).iso8601, stats,
    gear_ids: Object.entries(gear).filter(([k, v]) => v && v.id && k !== "shirt" && k !== "tabard").map(([, v]) => v.id),
    avatar: (media.avatar || c.avatar || {}).url,
    render: ((render.foreground || {}).url) || ((media["main-raw"] || {}).url),
  };
}

async function getJson(url, ttl) {
  try {
    const r = await fetch(url, { cf: { cacheTtl: ttl } });
    return r.ok ? await r.json() : null;
  } catch {
    return null;
  }
}

// 비교 기준: 오늘 아침 보고 기록 (없으면 어제, 그제). 저장소가 공개라 raw 로 읽는다.
async function morningRecord(now) {
  for (let back = 0; back < 3; back++) {
    const day = kstDate(new Date(now.getTime() - back * 86400e3));
    const rec = await getJson(`${RAW}/data/history/${day}.json`, 300);
    if (rec) return { rec, label: back === 0 ? "오늘 아침" : back === 1 ? "어제 아침" : `${day.slice(5).replace("-", "/")} 아침` };
  }
  return { rec: {}, label: "" };
}

function delta(now, before, dg = 0) {
  if (before == null || now == null) return "";
  const d = now - before;
  if (Number(d.toFixed(dg)) === 0) return "";
  return ` (${d > 0 ? "+" : ""}${num(d, dg)}${dg ? "%p" : ""})`;
}

function liveEmbed(base, ch, prev, ilvl, gearFile) {
  const p = prev || {}, ps = p.stats || {};
  const lvD = p.level ? ch.level - p.level : 0;
  const val = (k, dg = 0) => {
    const v = ch.stats[k];
    return v == null ? "-" : `**${num(v, dg)}${dg ? "%" : ""}**${delta(v, ps[k], dg)}`;
  };
  const link = ARMORY + encodeURIComponent(ch.slug);
  let desc = `### ${ch.level}레벨` + (lvD > 0 ? `  🔥 +${lvD}업!` : "");
  desc += `\n${ch.race} ${ch.class} · 특성 ${ch.spec_points}` + (ch.main_spec ? ` (${ch.main_spec})` : "");
  if (ch.guild) desc += `\n🛡️ <${ch.guild}>`;
  desc += `\n🔗 [전투정보실에서 보기](${link})`;
  if (gearFile) desc += `\n🧰 [내 아이템 보기](${base}/${encodeURIComponent(gearFile)}) · 🏆 [BiS 장비창 (ForG)](${base}/forg/${encodeURIComponent(gearFile)})`;
  const fields = [];
  const lv = ch.gear_ids.map((i) => ilvl[String(i)]).filter(Boolean);
  if (lv.length) {
    const avg = lv.reduce((a, b) => a + b, 0) / lv.length;
    fields.push({ name: "🎒 평균 템렙", value: `**${avg.toFixed(1)}**${delta(avg, p.avg_ilvl, 1).replace("%p", "")}`, inline: true });
  }
  const caster = (ch.stats.SPELLPOWER || 0) > (ch.stats.ATTACKPOWER || 0);
  const main = caster ? [["SPELLPOWER", "🔮 주문력"], ["ATTACKPOWER", "⚔️ 전투력"]] : [["ATTACKPOWER", "⚔️ 전투력"], ["SPELLPOWER", "🔮 주문력"]];
  for (const [k, lab] of main) if (ch.stats[k]) fields.push({ name: lab, value: val(k), inline: true });
  fields.push({ name: "🎯 치명타", value: val("CRITICALSTRIKE", 2), inline: true });
  fields.push({ name: "❤️ 생명력", value: val("HEALTH"), inline: true });
  if (ch.stats.MANA) fields.push({ name: "💧 마나", value: val("MANA"), inline: true });
  fields.push({ name: "🛡️ 방어도", value: val("ARMOR"), inline: true });
  const parts = [["STRENGTH", "힘"], ["AGILITY", "민첩"], ["INTELLECT", "지능"], ["STAMINA", "체력"], ["SPIRIT", "정신"]]
    .filter(([k]) => ch.stats[k] != null).map(([k, lab]) => `${lab} ${val(k)}`);
  if (parts.length) fields.push({ name: "📜 능력치", value: parts.slice(0, 3).join(" · ") + (parts.length > 3 ? "\n" + parts.slice(3).join(" · ") : ""), inline: false });
  if (ch.honor_kills) fields.push({ name: "🩸 명예 킬", value: `**${num(ch.honor_kills)}**${delta(ch.honor_kills, p.honor_kills)}`, inline: true });
  let footer = "";
  if (ch.updated) {
    const u = new Date(ch.updated);
    footer = `블리자드 전투정보실 갱신 ${kst(u).getUTCMonth() + 1}/${kst(u).getUTCDate()} ${kstHM(u)} (게임에서 나간 뒤에 바뀌어요)`;
  }
  const e = { title: ch.name, url: link, color: CLASS_COLOR[ch.class_enum] || 0x888888, description: desc, fields, footer: { text: footer } };
  if (ch.avatar) e.thumbnail = { url: ch.avatar };
  if (ch.render) e.image = { url: ch.render };
  return e;
}

// "/전투정보실" : 전투정보실을 지금 읽어서 답한다. 하나도 못 읽으면 한 시간마다 만든 카드로.
async function liveAnswer(base, wanted) {
  const now = new Date();
  const index = (await getJson(`${base}/cards/index.json`, 60)) || {};
  const known = (index.characters || []).length ? index.characters : DEFAULT_CHARS.map((slug) => ({ slug, name: slug.replace("-", " ") }));
  let list = known;
  if (wanted) {
    const w = norm(wanted);
    list = known.filter((c) => norm(c.slug) === w || norm(c.name) === w || norm(c.slug).startsWith(w));
    if (!list.length) return { content: `⚠️ '${wanted}' 캐릭터를 못 찾았어요.` };
  }
  const [results, morning, ilvl] = await Promise.all([
    Promise.allSettled(list.slice(0, 10).map((c) => fetchCharacter(c.slug))),
    morningRecord(now),
    getJson(`${base}/cards/ilvl.json`, 3600).then((x) => x || {}),
  ]);
  const ok = [], failed = [];
  results.forEach((r, n) => (r.status === "fulfilled" ? ok.push(r.value) : failed.push(list[n])));
  results.forEach((r, n) => r.status === "rejected" && console.log("armory fail", list[n].slug, String(r.reason)));
  if (!ok.length) {
    const old = await answer(base, wanted);
    old.content = "⚠️ 지금은 전투정보실을 못 읽어서, 마지막으로 만든 카드를 보여 드려요.\n" + (old.content || "");
    delete old.flags;
    return old;
  }
  const embeds = ok.map((ch) => liveEmbed(base, ch, morning.rec[ch.slug],
    ilvl, (known.find((c) => c.slug === ch.slug) || {}).gear));
  let content = `📯 **호드 전령** 정찰 보고 · 방금 전투정보실에서 읽음 (${kstHM(now)})`;
  if (morning.label) content += `\n괄호 안 숫자는 ${morning.label} 보고보다 바뀐 만큼이에요.`;
  if (failed.length) content += `\n⚠️ 못 읽음: ${failed.map((c) => c.name).join(", ")}`;
  return { content, embeds };
}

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
    if (c.gear) desc += `\n🧰 [내 아이템 보기](${base}/${encodeURIComponent(c.gear)}) · 🏆 [BiS 장비창 (ForG)](${base}/forg/${encodeURIComponent(c.gear)})`;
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

// GitHub Actions '전투정보실 그림 카드'(live-card.yml)를 깨운다. 상호작용 토큰을 넘겨 Actions 가 이 글을 직접 그림 카드로 고친다.
async function askCard(env, i, who) {
  try {
    const r = await fetch("https://api.github.com/repos/Enbywes/wow-daily/actions/workflows/live-card.yml/dispatches", {
      method: "POST",
      headers: { Authorization: `Bearer ${env.GH_DISPATCH_TOKEN}`, Accept: "application/vnd.github+json", "User-Agent": UA,
        "Content-Type": "application/json" },
      body: JSON.stringify({ ref: "main", inputs: { character: who || "", app_id: i.application_id, token: i.token } }),
    });
    if (!r.ok) console.log("github dispatch", r.status, (await r.text()).slice(0, 200));
    return r.ok;
  } catch (e) {
    console.log("github dispatch error", String(e));
    return false;
  }
}

// 지연 응답으로 남겨 둔 "생각 중" 글을 진짜 답으로 바꾼다 (봇 토큰 없이 상호작용 토큰으로)
async function followUp(i, work) {
  let data;
  try {
    data = await work();
  } catch (e) {
    console.log("live answer error", String(e));
    data = { content: "⚠️ 정찰 중에 문제가 생겼어요. 잠시 뒤 다시 불러 주세요." };
  }
  const r = await fetch(`https://discord.com/api/v10/webhooks/${i.application_id}/${i.token}/messages/@original`, {
    method: "PATCH", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ content: data.content || "", embeds: data.embeds || [], components: data.components || [] }),
  });
  if (!r.ok) console.log("discord followup", r.status, (await r.text()).slice(0, 300));
}

export default {
  async fetch(request, env, ctx) {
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
        "• `/전투정보실` 친구들 캐릭터 정보를 전투정보실에서 지금 읽어 와요 (캐릭터 칸에서 한 명만 고르기)\n" +
        "• `/가이드 듀로타` 지역 가이드와 지도 (레벨 숫자를 치면 맞는 지역)\n" +
        "• `/전문기술` 전문기술로 만들 좋은 아이템 페이지\n" +
        "• `/도움말` 이 안내" + (list ? "\n\n**지역 가이드**" + list : "") } });
    }
    if (i.type === 2 && i.data.name === "가이드") {
      const opt = opts.find((o) => o.name === "지역");
      return json({ type: 4, data: await guideAnswer(base, opt && opt.value) });
    }
    if (i.type === 2) { // /전투정보실 : 먼저 "생각 중"으로 답하고, 전투정보실을 읽은 뒤 글을 고친다
      const opt = opts.find((o) => o.name === "캐릭터");
      const who = opt && opt.value;
      ctx.waitUntil((async () => {
        // GitHub 열쇠가 있으면 그림 카드를 GitHub Actions 에 맡긴다 (1~2분 뒤 이 글이 그림 카드로 바뀜)
        const drawing = env.GH_DISPATCH_TOKEN ? await askCard(env, i, who) : false;
        await followUp(i, async () => {
          const d = await liveAnswer(base, who);
          if (drawing && d.embeds) d.content += "\n🎨 그림 카드 만드는 중… 1~2분 뒤 이 글이 그림 카드로 바뀌어요.";
          return d;
        });
      })());
      return json({ type: 5 });
    }
    return json({ type: 4, data: { content: "모르는 명령이에요.", flags: 64 } });
  },
};

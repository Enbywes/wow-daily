// ForG 장비 페이지(/forever/gear/<직업>?spec=&lv=)에서 칸별 1~5위를 한 줄씩 뽑는다.
// 사용: 명각 님 크롬(Claude in Chrome)에서 페이지를 연 뒤
//   1) 이 파일 내용을 실행  → window.__D 에 16줄 정도가 담김 (자세히를 모두 펼침)
//   2) window.__D.slice(0,3).join('\n') 처럼 3줄씩 읽어 <직업>.txt 에 붙여 넣기
// 줄 모양: 칸¦IDS 1위,다음,2위..5위¦후보 N개¦1¦이름¦L45¦얻는 곳¦…¦100%¦29.6¦다음¦54레벨¦이름¦136%¦2¦…
// tools/forg/build.py 의 parse_line 이 읽는다. ForG 원자료는 저장소에 넣지 않는다.
(async () => {
  for (const b of document.querySelectorAll('li[id^="me-row-"] button')) {
    if (b.innerText.trim() === '자세히') b.click();
  }
  await new Promise(r => setTimeout(r, 1500));
  const SKIP = new Set(['BiS', '비교', '레벨 추정', '효과', '월드 드랍', '두 개 껴요', '접기']);
  const out = [];
  for (const li of document.querySelectorAll('li[id^="me-row-"]')) {
    const slot = li.id.replace('me-row-', '');
    const ids = [];
    for (const a of li.querySelectorAll('a[href*="/forever/item/"]')) {
      const h = a.getAttribute('href');
      if (h.includes('#')) continue;
      const m = h.match(/\/forever\/item\/(\d+)/);
      if (m && ids[ids.length - 1] !== m[1]) ids.push(m[1]);
    }
    const T = li.innerText.split('\n').map(s => s.trim()).filter(Boolean);
    let i = T.findIndex(t => /^후보 \d+개$/.test(t));
    if (i < 0) continue;
    const row = [slot, 'IDS ' + ids.join(',')];
    for (; i < T.length; i++) {
      const t = T[i];
      if (t === '후보 비교') break;
      if (SKIP.has(t) || t.startsWith('BiS 대비') || t.includes('레벨이 되면')) continue;
      let m;
      if (/^후보 \d+개$/.test(t) || t === '다음' || /^\d+레벨$/.test(t) || /^\d+%$/.test(t) || /^-?\d+\.\d+$/.test(t) || /^[1-5]$/.test(t)) { row.push(t); continue; }
      if ((m = t.match(/요구 레벨 (\d+\??) · (.*)$/))) {
        row.push('L' + m[1], m[2].replace('경매장 거래', 'AH').replace('월드 드랍', 'WD').replace(/ · /g, '·'));
        continue;
      }
      if (/전용$/.test(t) && !/\d/.test(t)) { row.push(t); continue; }
      if (t.startsWith('평판 필요')) { row.push(t.replace(/ · /g, '·')); continue; }
      if ((m = t.match(/^([1-5])(\D.*)$/))) { row.push(m[1], m[2]); continue; }
      if (/\d/.test(t)) continue; // 능력치 줄
      if (/^후보 \d+개$/.test(row[row.length - 1])) row.push('1');
      row.push(t);
    }
    out.push(row.join('¦'));
  }
  window.__D = out;
  return out.length + '줄';
})()

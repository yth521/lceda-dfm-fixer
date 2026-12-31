// apply.js —— 按计划落修改，并做「原生 DRC 复验」。
// 入参（__CLI__.args）：
//   ops   : [{ id, kind: 'track'|'via', changes: {...}, rule }]       直接写入的修改
//   loops : [{ id, minW, tol, rule }]                                  需二分收敛的走线（间距类）
//   save  : true|false                                                 是否落盘
//   verify: true|false                                                 是否在最后复跑 DRC（默认 true）
// 返回：{ applied, loops, errors, verify, saved }

const args = __CLI__.args || {};
const applied = [];
const loopResults = [];
const errors = [];

const trackOf = async (id) => {
  const got = await eda.pcb_PrimitiveLine.get(id);
  return Array.isArray(got) ? got[0] : got;
};
const viaOf = async (id) => {
  const got = await eda.pcb_PrimitiveVia.get(id);
  return Array.isArray(got) ? got[0] : got;
};
const setTrackW = async (id, w) => {
  await eda.pcb_PrimitiveLine.modify(id, { lineWidth: w });
  const o = await trackOf(id);
  return o ? o.getState_LineWidth() : null;
};

// ---------- 1. 直接修改 ----------
for (const op of args.ops || []) {
  const rec = { id: op.id, kind: op.kind, rule: op.rule || null, ok: false, before: null, after: null, err: null };
  try {
    if (op.kind === 'track') {
      const o0 = await trackOf(op.id);
      rec.before = o0 ? { w: o0.getState_LineWidth() } : null;
      await eda.pcb_PrimitiveLine.modify(op.id, op.changes);
      const o1 = await trackOf(op.id);
      rec.after = o1 ? { w: o1.getState_LineWidth() } : null;
    } else if (op.kind === 'via') {
      const o0 = await viaOf(op.id);
      rec.before = o0 ? { hole: o0.getState_HoleDiameter(), dia: o0.getState_Diameter() } : null;
      await eda.pcb_PrimitiveVia.modify(op.id, op.changes);
      const o1 = await viaOf(op.id);
      rec.after = o1 ? { hole: o1.getState_HoleDiameter(), dia: o1.getState_Diameter() } : null;
    } else {
      throw new Error('unknown kind: ' + op.kind);
    }
    rec.ok = true;
  } catch (e) {
    rec.err = String((e && e.message) || e);
    errors.push({ phase: 'apply', id: op.id, err: rec.err });
  }
  applied.push(rec);
}

// ---------- 2. 间距类：二分收窄 + 每步原生复验 ----------
for (const lp of args.loops || []) {
  const trace = [];
  const countMine = async () => {
    const r = await eda.pcb_Drc.checkDetailed({ includeGroups: false });
    const mine = (r.violations || []).filter(
      (v) => (v.obj1 === lp.id || v.obj2 === lp.id) && /spacing/i.test(String(v.errorType || ''))
    );
    return { mine: mine.length, total: r.totalCount, state: r.state };
  };

  let startW = null;
  try {
    const o = await trackOf(lp.id);
    startW = o ? o.getState_LineWidth() : null;
  } catch (e) {
    errors.push({ phase: 'loop', id: lp.id, err: String((e && e.message) || e) });
  }
  const rec = { id: lp.id, rule: lp.rule || null, startW: startW, finalW: null, verdict: 'FAILED', trace: trace };

  if (startW != null) {
    // 2a. 探底：收到最小允许线宽还过不了，说明不是「过宽」的问题，直接回退给人工
    await setTrackW(lp.id, lp.minW);
    const atMin = await countMine();
    trace.push({ step: 'min', w: lp.minW, mine: atMin.mine, total: atMin.total });

    if (atMin.mine === 0) {
      // 2b. 二分：lo 必过、hi 必不过，逼近「仍能通过原生 DRC 的最大线宽」
      let lo = lp.minW;
      let hi = startW;
      let guard = 0;
      while (hi - lo > lp.tol && guard++ < 10) {
        const mid = Math.round(((lo + hi) / 2) * 100) / 100;
        await setTrackW(lp.id, mid);
        const c = await countMine();
        trace.push({ step: 'mid', w: mid, mine: c.mine, total: c.total });
        if (c.mine === 0) lo = mid;
        else hi = mid;
      }
      await setTrackW(lp.id, lo);
      rec.finalW = lo;
      rec.verdict = 'FIXED';
    } else {
      // 回退
      await setTrackW(lp.id, startW);
      rec.finalW = startW;
      rec.verdict = 'MANUAL';
    }
  }
  loopResults.push(rec);
}

// ---------- 3. 保存 & 最终复验 ----------
let saved = null;
if (args.save) {
  try {
    saved = await eda.pcb_Document.save();
  } catch (e) {
    errors.push({ phase: 'save', err: String((e && e.message) || e) });
    saved = false;
  }
}

let verify = null;
if (args.verify !== false) {
  const r = await eda.pcb_Drc.checkDetailed({ includeGroups: true });
  verify = {
    state: r.state,
    totalCount: r.totalCount,
    failedItems: r.failedItems,
    groups: r.groups,
    violations: (r.violations || []).map((v) => ({
      ruleName: v.ruleName,
      errorType: v.errorType,
      layerIds: v.layerIds,
      position: v.position,
      obj1: v.obj1,
      obj1Type: v.obj1Type,
      obj2: v.obj2,
      obj2Type: v.obj2Type,
      minDistance: v.minDistance,
      clearance: v.clearance,
    })),
  };
}

return { applied: applied, loops: loopResults, errors: errors, saved: saved, verify: verify };

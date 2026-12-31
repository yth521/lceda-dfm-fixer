// analyze.js —— 打开工程里的 PCB 文档，跑原生 DRC，顺带取出规则阈值与违规涉及图元的状态。
// 入参：无（__CLI__.args 可忽略）
// 返回：{ pcbUuid, limits, drc, violations, states }
// 工程刚 open 时项目树可能还没就绪：轮询到 cpcb uuid 出现为止
let info = null;
for (let i = 0; i < 40; i++) {
  try {
    await eda.dmt_Project.waitForReady();
    const cur = await eda.dmt_Project.getCurrentProjectInfo();
    if (cur && cur.data && cur.data[0] && cur.data[0].pcb && cur.data[0].pcb.uuid) {
      info = cur;
      break;
    }
  } catch (e) {
    // 还没就绪，继续等
  }
  await new Promise((r) => setTimeout(r, 500));
}
if (!info) throw new Error('工程树未就绪（40 次轮询后仍拿不到 PCB uuid）');
const pcbUuid = info.data[0].pcb.uuid;
const tabId = await eda.dmt_EditorControl.openDocument(pcbUuid);
await eda.dmt_EditorControl.waitForDocumentReady(tabId);

// ---- 1. 原生 DRC ----
const res = await eda.pcb_Drc.checkDetailed({ includeGroups: false });
const violations = (res.violations || []).map((v) => ({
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
  explanation: v.explanation,
}));

// ---- 2. 规则阈值（只取本工具用得到的三个：最小线宽 / 最小孔径 / 最小过孔外径）----
const mm2mil = (mm) => mm / 0.0254;
const limits = { ruleConfigName: null, minTrackWidthMm: null, viaHoleMinMm: null, viaOuterMinMm: null };
try {
  const cfg = await eda.pcb_Drc.getCurrentRuleConfiguration();
  limits.ruleConfigName = cfg && cfg.name;
  const ph = cfg.config.Physics;
  const trackKeys = Object.keys(ph.Track);
  limits.trackRuleKey = trackKeys[0];
  const td = ph.Track[trackKeys[0]].form.data;
  const tk = Object.keys(td)[0];
  limits.minTrackWidthMm = td[tk].minValue;
  const vf = ph['Via Size'].viaSize.form;
  limits.viaHoleMinMm = vf.viaInnerdiameterMin;
  limits.viaOuterMinMm = vf.viaOuterdiameterMin;
} catch (e) {
  limits.error = String((e && e.message) || e);
}
limits.minTrackWidthMil = limits.minTrackWidthMm == null ? null : mm2mil(limits.minTrackWidthMm);
limits.viaHoleMinMil = limits.viaHoleMinMm == null ? null : mm2mil(limits.viaHoleMinMm);
limits.viaOuterMinMil = limits.viaOuterMinMm == null ? null : mm2mil(limits.viaOuterMinMm);

// ---- 3. 违规涉及的图元状态（只读被判违规的那几个，不整板扫描）----
const trackIds = new Set();
const viaIds = new Set();
for (const v of violations) {
  const et = String(v.errorType || '').toLowerCase();
  // 注意：Track Error / Via Size 这两类违规的 obj*Type 是空串，只能靠 errorType 判类型；
  // 间距类的 obj*Type 才会老实写 'Track' / 'Via' / 'Copper Region(Filled)' / 'SMD Pad'。
  const t1 = v.obj1Type === 'Track' || et.includes('track error');
  const t2 = v.obj2Type === 'Track' || et.includes('track error');
  const v1 = v.obj1Type === 'Via' || et.includes('via size');
  const v2 = v.obj2Type === 'Via' || et.includes('via size');
  if (t1 && v.obj1) trackIds.add(v.obj1);
  if (t2 && v.obj2) trackIds.add(v.obj2);
  if (v1 && v.obj1) viaIds.add(v.obj1);
  if (v2 && v.obj2) viaIds.add(v.obj2);
}
const states = { tracks: {}, vias: {} };
for (const id of trackIds) {
  try {
    const got = await eda.pcb_PrimitiveLine.get(id);
    const o = Array.isArray(got) ? got[0] : got;
    states.tracks[id] = o
      ? { id: id, w: o.getState_LineWidth(), net: o.getState_Net(), layer: o.getState_Layer(), locked: o.getState_PrimitiveLock() }
      : { id: id, error: 'not found' };
  } catch (e) {
    states.tracks[id] = { id: id, error: String((e && e.message) || e) };
  }
}
for (const id of viaIds) {
  try {
    const got = await eda.pcb_PrimitiveVia.get(id);
    const o = Array.isArray(got) ? got[0] : got;
    states.vias[id] = o
      ? {
          id: id,
          hole: o.getState_HoleDiameter(),
          dia: o.getState_Diameter(),
          net: o.getState_Net(),
          viaType: o.getState_ViaType(),
          x: o.getState_X(),
          y: o.getState_Y(),
          locked: o.getState_PrimitiveLock(),
        }
      : { id: id, error: 'not found' };
  } catch (e) {
    states.vias[id] = { id: id, error: String((e && e.message) || e) };
  }
}

return {
  pcbUuid: pcbUuid,
  limits: limits,
  drc: { state: res.state, totalCount: res.totalCount, failedItems: res.failedItems },
  violations: violations,
  states: states,
};

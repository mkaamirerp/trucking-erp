first of all reference design is wrong thi is the real reference desing with explanation and picel by pixel    

<pasted_content id="d11c">
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Onboarding Review · Compensation (mockup)</title>
<link href="https://fonts.googleapis.com/css2?family=Bebas+Neue&display=swap" rel="stylesheet">
<style>
:root{--bg:#0D0F14;--surface:#141720;--surf2:#1C1F2B;--heading:#F59E0B;--text:#E8ECF4;--muted:#7A8299;--border:#252A38;--strong:#3A3F52;--accent:#60A5FA;--green:#2ECC71;--red:#F87171}
*{box-sizing:border-box}
body{margin:0;color:var(--text);font:14px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;
  background-color:var(--bg);
  background-image:linear-gradient(rgba(255,255,255,.025) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.025) 1px,transparent 1px);
  background-size:76px 76px}
.bebas{font-family:'Bebas Neue',sans-serif}

/* app nav */
.nav{background:#0A0C11;border-bottom:1px solid var(--border);display:flex;align-items:flex-end;gap:26px;padding:6px 18px 10px;color:var(--muted);font-size:15px}
.nav .brand{display:flex;align-items:center;gap:10px;color:var(--text);font-weight:700;font-size:18px;margin-right:12px;align-self:center}
.nav .brand i{font-style:normal;background:var(--heading);color:#111;border-radius:6px;font-size:12px;padding:3px 5px;font-weight:800}
.grp{display:flex;flex-direction:column;gap:6px}
.grp small{font-size:10px;letter-spacing:1.5px;color:var(--muted);height:12px}
.grp div{display:flex;gap:24px}
.nav .on{color:var(--text);font-weight:700;border-bottom:2px solid var(--heading);padding-bottom:6px}

/* page header */
.hdr{margin:30px 4px 0;background:var(--surface);border-bottom:2px solid var(--heading);}
.hdr-in{max-width:1300px;margin:0 auto;height:78px;display:flex;align-items:center;gap:18px;padding:0 24px 0 250px}
.back{color:var(--muted)}
.logo{font-family:'Bebas Neue',sans-serif;font-size:28px;letter-spacing:3px;color:var(--heading)}
.vl{width:1px;height:28px;background:var(--border)}
.name{font-family:'Bebas Neue',sans-serif;letter-spacing:1.5px;font-size:15px;color:var(--heading);background:rgba(245,158,11,.15);border-radius:6px;padding:8px 16px}
.stat{font-family:'Bebas Neue',sans-serif;letter-spacing:1.5px;font-size:14px;color:var(--heading)}
.stat:before{content:"● ";font-size:10px}
.meta{color:var(--strong);font-size:13px}
.sp{flex:1}
.approve{background:var(--green);color:#06140f;font-family:'Bebas Neue',sans-serif;letter-spacing:2px;font-size:18px;width:158px;text-align:center;padding:12px 0;border-radius:6px}
.reject{color:var(--red);font-family:'Bebas Neue',sans-serif;letter-spacing:2px;font-size:18px;width:170px;text-align:center}

/* layout */
.page{max-width:1290px;margin:30px auto 80px;display:grid;grid-template-columns:860px 400px;gap:14px;padding-left:20px}
.panel{background:var(--surface);border:1px solid var(--border);border-radius:12px;overflow:hidden;margin-bottom:12px}
.ph{display:flex;align-items:center;gap:12px;padding:0 26px;height:60px;cursor:default}
.ph .ic{font-size:18px;width:20px;text-align:center}
.ph .t{flex:1;font-family:'Bebas Neue',sans-serif;font-size:20px;letter-spacing:.08em}
.ph .ch{color:var(--muted);font-size:13px;transition:transform .2s}
.panel.live .ph{cursor:pointer}
.panel.open .ch{transform:rotate(180deg)}
.panel.live.open .ph{border-bottom:1px solid var(--border)}
.reqdoc{border:1px solid var(--heading);color:var(--heading);font-family:'Bebas Neue',sans-serif;letter-spacing:1.5px;font-size:15px;border-radius:6px;padding:9px 16px;margin-left:10px}
.pb{display:none;padding:18px 26px 22px}
.panel.open .pb{display:block}
.new{font-size:10px;letter-spacing:1px;font-weight:700;color:#06140f;background:var(--heading);border-radius:4px;padding:2px 6px;margin-left:8px;font-family:-apple-system,Segoe UI,Arial,sans-serif}

/* side */
.side{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:22px 24px;align-self:start}
.side h4{margin:0 0 22px;font-family:'Bebas Neue',sans-serif;letter-spacing:2px;color:var(--muted);font-size:16px;font-weight:400}
.kv{margin-bottom:18px}.kv small{display:block;font-size:11px;letter-spacing:1.5px;color:var(--muted);font-weight:700;margin-bottom:4px}
.kv b{font-weight:500}

/* compensation */
.step{border:1px solid var(--border);border-radius:10px;background:var(--surf2);padding:14px 16px;margin-bottom:10px}
.step[hidden]{display:none}
.sh{display:flex;align-items:center;gap:8px;margin-bottom:10px}
.num{width:20px;height:20px;border-radius:50%;display:inline-grid;place-items:center;background:var(--heading);color:#111;font-weight:800;font-size:11px}
.st{font-family:'Bebas Neue',sans-serif;font-size:15px;letter-spacing:.1em}
.hint{font-size:11px;color:var(--muted);margin-left:auto}
.chips{display:flex;gap:8px;flex-wrap:wrap}
.chip{border:1px solid var(--strong);border-radius:8px;padding:8px 14px;cursor:pointer;background:var(--surface);font-weight:600;user-select:none}
.chip:hover{border-color:var(--accent)}
.chip.on{border-color:var(--heading);background:rgba(245,158,11,.14);color:#fff}
.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px 14px;margin-top:12px}
.f label{display:block;font-size:10px;font-weight:700;letter-spacing:1px;text-transform:uppercase;color:var(--muted);margin-bottom:5px}
.f input,.f select{width:100%;background:var(--surface);color:var(--text);border:1px solid var(--strong);border-radius:7px;padding:8px 10px;font:inherit}
input:focus,select:focus{outline:none;border-color:var(--accent)}
.pre{position:relative}.pre span{position:absolute;left:10px;top:50%;transform:translateY(-50%);color:var(--muted)}
.pre input{padding-left:22px}
.suf{position:relative}.suf span{position:absolute;right:10px;top:50%;transform:translateY(-50%);color:var(--muted);font-size:12px}
.note{font-size:12px;color:var(--muted);margin-top:8px}
.todo{border:1px dashed var(--strong);border-radius:8px;padding:12px;color:var(--muted);font-size:12px}
table{width:100%;border-collapse:collapse;margin-top:6px}
th{font-size:10px;letter-spacing:1px;text-transform:uppercase;color:var(--muted);text-align:left;padding:6px 8px;border-bottom:1px solid var(--border)}
td{padding:7px 8px;border-bottom:1px solid var(--border);vertical-align:middle}
tr:last-child td{border-bottom:0}
.who{display:inline-flex;gap:4px;white-space:nowrap}
.who b{box-sizing:border-box;min-width:116px;text-align:center;line-height:18px;padding:5px 10px;font-weight:600;cursor:pointer;color:var(--muted);font-size:12px;border:1px solid var(--strong);border-radius:7px;white-space:nowrap}
.who b.on{background:rgba(245,158,11,.18);color:#fff;border-color:var(--heading)}
.pickone{color:var(--red);font-size:12px}
td input,td select{background:var(--surface);color:var(--text);border:1px solid var(--strong);border-radius:6px;padding:6px 8px;font:inherit;width:100%}
.dim{color:var(--muted);font-size:12px}
.sub td{background:rgba(96,165,250,.05)}
.add{margin-top:10px;display:inline-block;color:var(--accent);font-weight:600;cursor:pointer;font-size:12px}
.save{margin-top:14px;display:flex;justify-content:flex-end}
.save b{background:var(--heading);color:#111;padding:9px 18px;border-radius:7px;font-family:'Bebas Neue',sans-serif;letter-spacing:.12em;font-size:16px}
.paybox{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px 14px;margin-top:10px;padding-top:10px;border-top:1px dashed var(--border)}
.days{display:flex;gap:4px}.days b{width:30px;height:36px;display:grid;place-items:center;border:1px solid var(--strong);border-radius:7px;cursor:pointer;color:var(--muted);background:var(--surface)}.days.ro b{cursor:default;opacity:.8}.days b.on{border-color:var(--heading);background:rgba(245,158,11,.18);color:#fff}
.addbox{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px 14px;margin-top:10px;padding:12px;border:1px dashed var(--strong);border-radius:8px}.addbox[hidden]{display:none}.addbtn{display:inline-block;background:var(--heading);color:#111;padding:8px 16px;border-radius:7px;font-family:'Bebas Neue',sans-serif;letter-spacing:.12em;cursor:pointer}
.calc{font-size:12px;color:var(--green);margin-top:6px}.calc.open{color:var(--heading)}
.rule{margin-top:14px;border:1px solid var(--border);border-radius:10px;padding:14px 16px;font-size:12px;color:var(--muted);background:var(--surface)}.rule h5{margin:0 0 8px;font-family:'Bebas Neue',sans-serif;letter-spacing:.1em;font-size:14px;color:var(--text);font-weight:400}.rule table td,.rule table th{padding:4px 8px;font-size:12px}.rule b{color:var(--text)}
.rules-all{max-width:1270px;margin:0 auto 80px;padding:22px 26px;background:var(--surface);border:1px solid var(--border);border-radius:12px;color:var(--muted);font-size:13px;line-height:1.55}
.rules-all h3{margin:0 0 14px;font-family:'Bebas Neue',sans-serif;letter-spacing:.1em;font-weight:400;font-size:20px;color:var(--heading)}
.rules-all h4{margin:18px 0 6px;font-family:'Bebas Neue',sans-serif;letter-spacing:.1em;font-weight:400;font-size:16px;color:var(--text)}
.rules-all ul{margin:0;padding-left:18px}.rules-all b{color:var(--text)}
.rules-all .formula{margin:8px 0;padding:10px 14px;border-left:3px solid var(--heading);background:var(--surf2);font-family:ui-monospace,Consolas,monospace;font-size:12px;color:var(--text)}
.rules-all table{width:auto;margin:6px 0}.rules-all td,.rules-all th{padding:5px 12px}
.rules-all .open li{color:var(--heading)}.rules-all .small{font-size:12px}
.mock{position:fixed;right:14px;bottom:12px;font-size:11px;color:var(--muted);background:var(--surface);border:1px solid var(--border);border-radius:999px;padding:5px 10px}
</style>
</head>
<body>

<div class="nav">
  <div class="brand"><i>FP</i>FleetPro</div>
  <div class="grp"><small></small><div><span>Dashboard</span></div></div>
  <div class="grp"><small>DISPATCH</small><div><span>Dispatch</span><span>Trip Container</span><span>Loads</span><span>Trips</span><span>Email</span><span>Intake</span></div></div>
  <div class="grp"><small>FLEET</small><div><span>People</span><span class="on">Review</span><span>Fleet</span><span>Brokers</span></div></div>
  <div class="grp"><small>FINANCE</small><div><span>Fuel</span><span>Tolls</span><span>Payroll</span><span>Cards</span><span>Docs</span></div></div>
</div>

<div class="hdr"><div class="hdr-in">
  <span class="back">← Back</span><span class="logo">FLEETPRO</span><span class="vl"></span>
  <span class="name">JOHN APPLICANT</span><span class="stat">SUBMITTED</span><span class="meta">DRIVER &nbsp; #3</span>
  <span class="sp"></span><span class="approve">APPROVE</span><span class="reject">REJECT</span>
</div></div>

<div class="page">
 <div>
  <div class="panel"><div class="ph"><span class="ic">✏️</span><span class="t">Admin · Review Corrections</span><span class="ch">▼</span></div></div>
  <div class="panel"><div class="ph"><span class="ic">🪪</span><span class="t">Step 1 — Driver's License</span><span class="ch">▼</span></div></div>
  <div class="panel"><div class="ph"><span class="ic">👤</span><span class="t">Step 2 — Personal Information</span><span class="ch">▼</span></div></div>
  <div class="panel"><div class="ph"><span class="ic">🏢</span><span class="t">Step 3 — Work History &amp; References</span><span class="ch">▼</span></div></div>
  <div class="panel"><div class="ph"><span class="ic">📁</span><span class="t">Step 4 — Uploaded Documents</span><span class="ch">▼</span><span class="reqdoc">Request Documents</span></div></div>
  <div class="panel"><div class="ph"><span class="ic">✍️</span><span class="t">Step 4 — Agreements &amp; Certifications</span><span class="ch">▼</span></div></div>

  <div class="panel live open">
   <div class="ph" onclick="this.parentElement.classList.toggle('open')"><span class="ic">💰</span><span class="t">Step 5 — Compensation<span class="new">NEW</span></span><span class="ch">▼</span></div>
   <div class="pb">

      <!-- STEP 1 -->
      <div class="step">
        <div class="sh"><span class="num">1</span><span class="st">Kind of hire</span><span class="hint">Pick one</span></div>
        <div class="chips" data-group="hire">
          <span class="chip" data-v="company">Company</span>
          <span class="chip" data-v="oo">Owner-operator</span>
          <span class="chip" data-v="staffing">Staffing</span>
          <span class="chip" data-v="contractor">Contractor</span>
        </div>
        <div class="grid">
          <div class="f"><label>Hire date <span style="color:var(--heading)">· required at Approve</span></label><input type="date" class="js-hire"></div>
          <div class="f"><label>Start date <span style="color:var(--heading)">· required at Approve</span></label><input type="date" class="js-start" value="2026-11-23"></div>
        </div>
      </div>

      <!-- STEP 2: COMPANY -->
      <div class="step" id="s-company" hidden>
        <div class="sh"><span class="num">2</span><span class="st">How is he paid</span></div>
        <div class="chips" data-group="cpay">
          <span class="chip" data-v="mile">Per mile</span>
          <span class="chip" data-v="hour">Hourly</span>
          <span class="chip" data-v="salary">Salary</span>
        </div>

        <div id="c-mile" hidden>
          <div class="grid">
            <div class="f"><label>Rate per mile</label><div class="pre"><span>$</span><input placeholder="0.65"></div></div>
            <div class="f"><label>Empty miles</label>
              <select class="js-empty"><option value="">Choose…</option><option value="paid">Paid</option><option value="no">Not paid</option></select></div>
            <div class="f js-emptyrate" hidden><label>Empty mile rate</label><div class="pre"><span>$</span><input placeholder="same or different"></div></div>
            <div class="f"><label>Miles counted by</label>
              <input value="Google miles" disabled></div>
            <div class="f"><label>Pay frequency</label><select class="js-payfreq"><option value="">Choose…</option><option>Weekly</option><option>Biweekly</option><option>Semi-monthly</option><option>Monthly</option></select></div>
          </div>
          <div class="js-paybox"></div>
        </div>

        <div id="c-hour" hidden>
          <div class="grid">
            <div class="f"><label>Rate per hour</label><div class="pre"><span>$</span><input placeholder="25.00"></div></div>
            <div class="f"><label>Pay frequency</label><select class="js-payfreq"><option value="">Choose…</option><option>Weekly</option><option>Biweekly</option><option>Semi-monthly</option><option>Monthly</option></select></div>
          </div>
          <div class="js-paybox"></div>
        </div>

        <div id="c-salary" hidden>
          <div class="grid">
            <div class="f"><label>Yearly salary</label><div class="pre"><span>$</span><input placeholder="60,000"></div></div>
            <div class="f"><label>Pay frequency</label><select class="js-payfreq"><option value="">Choose…</option><option>Weekly</option><option>Biweekly</option><option>Semi-monthly</option><option>Monthly</option></select></div>
          </div>
          <div class="js-paybox"></div>
        </div>
      </div>


      <!-- STEP 3: COMPANY EMPLOYEE — overtime, vacation, source deductions (§3E) -->
      <div class="step" id="s-emp" hidden>
        <div class="sh"><span class="num">3</span><span class="st">Employee pay rules</span><span class="hint">Company hires only · Payroll MASTER §3E</span></div>
        <div class="grid">
          <div class="f"><label>Overtime</label><select><option value="">Choose…</option><option>No overtime</option><option>After 40 h / week</option><option>After 44 h / week</option><option>After 50 h / week</option><option>After 60 h / week</option></select></div>
          <div class="f"><label>Overtime rate</label><input value="1.5 ×" disabled></div>
          <div class="f"><label>Province of employment</label><select><option value="">Choose…</option><option>Ontario</option><option>Federal (Canada Labour Code)</option><option>Other province…</option></select></div>
          <div class="f"><label>Vacation pay</label><div class="suf"><input placeholder="4"><span>% of wages</span></div></div>
          <div class="f"><label>Vacation pay method</label><select><option value="">Choose…</option><option>Accrue — pay when taken</option><option>Pay every pay</option></select></div>
          <div class="f"></div>
          <div class="f"><label>TD1 federal claim</label><div class="pre"><span>$</span><input placeholder="basic or amount"></div></div>
          <div class="f"><label>TD1 provincial claim</label><div class="pre"><span>$</span><input placeholder="basic or amount"></div></div>
          <div class="f"><label>Extra tax per pay (optional)</label><div class="pre"><span>$</span><input placeholder="0"></div></div>
          <div class="f"><label>CPP</label><select><option>Deduct</option><option>Exempt</option></select></div>
          <div class="f"><label>EI</label><select><option>Deduct</option><option>Exempt</option></select></div>
        </div>
        <div class="grid" id="empEscrow">
          <div class="f"><label>Escrow</label><select class="js-empesc"><option value="">Choose…</option><option value="no">No escrow</option><option value="yes">Escrow</option></select></div>
          <div class="f js-empesc-f" hidden><label>Total to hold</label><div class="pre"><span>$</span><input placeholder="2,500"></div></div>
          <div class="f js-empesc-f" hidden><label>Amount per month</label><div class="pre"><span>$</span><input placeholder="200"></div></div>
        </div>
        <div class="note">Legal minimums: overtime Ontario 44 h · local cartage 50 h · highway transport 60 h (hours responsible for the truck). Vacation Ontario 4% (6% from 5 years) · federal 4% / 6% after 5 years / 8% after 10 years. Lower % or later overtime than the law is refused.</div>
      </div>

      <!-- STEP 2: OWNER-OPERATOR -->
      <div class="step" id="s-oo" hidden>
        <div class="sh"><span class="num">2</span><span class="st">How is he paid</span></div>
        <div class="chips" data-group="opay">
          <span class="chip" data-v="mile">Per mile</span>
          <span class="chip" data-v="comm">Commission</span>
        </div>

        <div id="o-mile" hidden>
          <div class="grid">
            <div class="f"><label>Rate per mile</label><div class="pre"><span>$</span><input placeholder="1.92"></div></div>
            <div class="f"><label>Empty miles</label>
              <select class="js-empty"><option value="">Choose…</option><option value="paid">Paid</option><option value="no">Not paid</option></select></div>
            <div class="f js-emptyrate" hidden><label>Empty mile rate</label><div class="pre"><span>$</span><input placeholder="same or different"></div></div>
            <div class="f"><label>Miles counted by</label>
              <input value="Google miles" disabled></div>
            <div class="f"><label>Pay frequency</label><select class="js-payfreq"><option value="">Choose…</option><option>Weekly</option><option>Biweekly</option><option>Semi-monthly</option><option>Monthly</option></select></div>
          </div>
          <div class="js-paybox"></div>
        </div>

        <div id="o-comm" hidden>
          <div class="grid">
            <div class="f"><label>Company keeps</label><div class="suf"><input placeholder="10"><span>% of gross</span></div></div>
            <div class="f"><label>Pay frequency</label><select class="js-payfreq"><option value="">Choose…</option><option>Weekly</option><option>Biweekly</option><option>Semi-monthly</option><option>Monthly</option></select></div>
          </div>
          <div class="js-paybox"></div>
          <div class="note">Gross = <b>customer rate</b> on the load, not the RC (broker) rate.</div>
        </div>
      </div>

      <!-- STEP 3: O/O DEDUCTIONS (after Commission) -->
      <div class="step" id="s-ded" hidden>
        <div class="sh"><span class="num">3</span><span class="st">Deductions</span><span class="hint">Who pays each one</span></div>
        <table>
          <thead><tr><th style="width:18%">Item</th><th style="width:28%;white-space:nowrap">Who pays</th><th>Bill amount &nbsp;·&nbsp; per</th></tr></thead>
          <tbody id="dedrows"></tbody>
        </table>
        <span class="add js-addline">+ Add expense line</span>
        <div class="addbox" id="addbox" hidden>
          <div class="f"><label>Expense type</label><select id="addType"></select></div>
          <div class="f js-newtype" hidden><label>New type name</label><input id="newName" placeholder="e.g. Phone, Insurance – Cargo"></div>
          <div class="f js-newtype" hidden><label>How it is charged</label><select id="newKind"><option value="">Choose…</option><option value="month">Monthly bill</option><option value="ins">Insurance rule</option><option value="escrow">Escrow</option><option value="actual">Actual charge</option></select></div>
          <div class="f" style="align-self:end"><span class="addbtn" id="addGo">ADD</span></div>
        </div>
              </div>

      <!-- STAFFING / CONTRACTOR -->
      <div class="step" id="s-other" hidden>
        <div class="sh"><span class="num">2</span><span class="st" id="otherTitle"></span></div>
        <div class="todo">Not defined yet. We'll decide this one together.</div>
      </div>

      <div class="save" id="saveRow" hidden><span class="dim" style="margin-right:14px;align-self:center">On Approve: agreement PDF is generated and a signing link is sent to the hired person (§3F)</span><b>SAVE COMPENSATION</b></div>
    
   </div>
  </div>
 </div>

 <div class="side">
  <h4>Application Status</h4>
  <div class="kv"><span class="stat">SUBMITTED</span></div>
  <div class="kv"><small>APPLICATION ID</small><b>#3</b></div>
  <div class="kv"><small>APPLICATION TYPE</small><b>DRIVER</b></div>
  <div class="kv"><small>REQUESTED ROLE</small><b>DRIVER</b></div>
  <div class="kv"><small>SOURCE</small><b>invite_link</b></div>
  <div class="kv"><small>CREATED</small><b>Nov 18, 2026, 02:33 a.m.</b></div>
  <div class="kv"><small>SUBMITTED</small><b>Nov 18, 2026, 02:38 a.m.</b></div>
  <div class="kv"><small>SETUP STATUS</small><b>pending</b></div>
 </div>
</div>

<div class="rules-all">
  <h3>Rules &amp; formulas — read this before building (details: Payroll MASTER §3B–§3F, Fuel MASTER §3.C)</h3>

  <h4>1 · Kind of hire and pay method</h4>
  <ul>
    <li><b>Company:</b> per mile (rate, empty miles paid or not + empty rate, miles counted by Google or hub miles), hourly (rate per hour) or salary (yearly amount).</li>
    <li><b>Miles: always Google miles.</b> How they are calculated is a backend setting, not on this screen: city to city (rate con), ZIP/postal to ZIP/postal (rate con pickup and drop), or full address to address.</li>
    <li><b>Owner-operator:</b> per mile (same fields) or commission. <b>Commission = company keeps X% of gross; gross = the load's customer rate, not the RC (broker) rate.</b> The code stores the % <i>paid</i>: keeps 25% → stored 0.75.</li>
    <li><b>Four kinds:</b> Company, Owner-operator, Staffing, Contractor. Staffing and Contractor details come later.</li>
    <li>No method, rate or option is preselected by role.</li>
    <li><b>Save vs Approve:</b> Save never blocks — save partial setup and come back to the application later. Only the green <b>Approve</b> checks that everything required is filled (hire date and start date included) and refuses with a list of what is missing.</li>
    <li><b>Hire date</b> = the day the hire is agreed. <b>Start date</b> = his first day of work; pay periods, the first payday and vacation-pay anniversaries count from the start date.</li>
  </ul>

  <h4>2 · Pay frequency, payday and hold (§3D)</h4>
  <ul>
    <li>Pay frequency: Weekly, Biweekly, Semi-monthly or Monthly — chosen once, next to the pay method. Every pay and every deduction follows it.</li>
    <li><b>Payday weekday (M T W T F S S):</b> company employees — one company setting for everyone (admin page, TODO), shown read-only here; owner-operators — admin picks per person at hiring or in People. The first payday is calculated.</li>
    <li><b>Biweekly cycle:</b> target is one company cycle in the admin page (TODO); until then it starts from each person's start date.</li>
    <li><b>Start mid-week:</b> the first period starts on the Monday of that week; paid only for days worked.</li>
    <li><b>Holiday or weekend payday → the business day before</b> (Fri Dec 25 → Thu Dec 24).</li>
    <li>Semi-monthly: admin sets two dates (e.g. 1st and 16th). Monthly: one date.</li>
    <li><b>Hold (pay in arrears):</b> No hold, 1 week or 2 weeks — same list for every frequency, semi-monthly and monthly too. <b>Default 1 week</b> (the only default on this screen).</li>
    <li>Leaving: held pay is always paid on the final settlement. Hold is not escrow.</li>
  </ul>
  <div class="formula">Work weeks run Monday → Sunday. First period starts on the start date.<br>
  Period = 1 week (weekly) or 2 weeks (biweekly).<br>
  <b>Payday = the chosen weekday in the period's last week (Mon–Sun) + hold weeks</b></div>
  <table>
    <tr><th>Start Mon Nov 23, 2026 · payday Friday</th><th>Period</th><th>No hold</th><th>1 week hold</th><th>2 weeks hold</th></tr>
    <tr><td>Weekly</td><td>Nov 23 – Nov 29</td><td>Fri Nov 27</td><td><b>Fri Dec 4</b></td><td>Fri Dec 11</td></tr>
    <tr><td>Biweekly</td><td>Nov 23 – Dec 6</td><td>Fri Dec 4</td><td><b>Fri Dec 11</b></td><td>Fri Dec 18</td></tr>
  </table>

  <h4>3 · Deductions (owner-operator, per mile or commission) (§3B, §3C)</h4>
  <ul>
    <li>Each item: <b>who pays</b> (Company / Owner-operator). Company = company cost, no deduction.</li>
    <li><b>Every line must have one choice</b> (Company or Owner-operator; No escrow or Escrow). <b>Nothing is selected by default.</b> Save allows blanks; <b>Approve refuses</b> and lists every line with no choice — otherwise that expense would land nowhere. Approve check only (Onboarding MASTER).</li>
    <li><b>Insurance (special case):</b> amount, period (<b>per month — default — or per year</b>, no quarterly) and due date picked at hiring. Monthly = <b>whole amount once a month, on the last pay on or before the due day</b> (paid in advance; biweekly = one pay $0, the other the full amount). Admin may choose "split across pays" instead — any option is fine as long as the monthly / yearly total comes out exact. Yearly premium = spread over every pay, year total exact.</li>
    <li><b>Adding an expense (no migration):</b> "+ Add expense line" → pick a type from the company list, or "+ New type" right here (name + how it is charged: monthly bill, insurance rule, escrow or actual charge). A new type is a row of data that reuses existing math. Several insurances = several lines (Insurance – Cargo, – Physical damage …), each with its own amount and due day.</li>
    <li>Recurring bills (parking, ELD): <b>bill amount + period — per month, per quarter or per year only</b>. No frequency per line — taken on his pay frequency.</li>
    <li><b>Quarterly / yearly bills:</b> whole amount once, on the first pay on or after the due date.</li>
    <li><b>First / last month:</b> only the parts whose pay dates fall inside the agreement (starts with one biweekly pay left → $750).</li>
    <li><b>Escrow — any kind of driver</b> (owner-operators and company drivers; for company drivers it works like an insurance-deductible reserve): switch <b>No escrow / Escrow</b>, company decides. If Escrow: total to hold + amount per period; same split rule; stops when the total is reached; balance returned on the final settlement.</li>
    <li><b>Tolls, plates, IFTA: only who pays — no amount at hiring.</b> If owner-operator: tolls deducted on his pay cycle; plates (yearly) and IFTA (each quarter) deducted once, on the first pay after the actual charge is known.</li>
    <li>Fuel: one of four discount options — pump/retail (no discount passed), full provider discount, fixed $ per litre/gallon, or % of the provider discount.</li>
  </ul>
  <div class="formula">Insurance monthly → whole amount on the last pay on or before the due day; other pays $0.<br>
  Insurance yearly → part = yearly ÷ pays per year (52 / 26 / 24 / 12); cents on the last pay; year total exact.<br>
  Other quarterly / yearly bill → whole amount once, first pay on or after the due date.<br>
  Monthly bill → <b>part = monthly amount ÷ parts</b>, one part per pay in pay-date order; extra pays in that month take $0.<br>
  Parts: Weekly 4 · Biweekly 2 · Semi-monthly 2 · Monthly 1.<br>
  A pay belongs to the month of its pay date. Cents: parts rounded down, remainder on the last part.</div>
  <table>
    <tr><th>Paid</th><th>$1,500 per month</th><th>Extra pay</th><th>Year</th></tr>
    <tr><td>Weekly</td><td>$375 × 4</td><td>5th pay $0</td><td>$18,000</td></tr>
    <tr><td>Biweekly</td><td>$750 × 2</td><td>3rd pay $0 (twice a year)</td><td>24 × $750 = $18,000</td></tr>
    <tr><td>Semi-monthly</td><td>$750 × 2</td><td>none</td><td>$18,000</td></tr>
    <tr><td>Monthly</td><td>$1,500 × 1</td><td>none</td><td>$18,000</td></tr>
  </table>
  <div class="small">Rejected: spreading over all 26 pays ($692.31) and changing the amount by how many pays fall in the month ($750 / $500).</div>

  <h4>4 · Company employees — overtime, vacation pay, source deductions (§3E)</h4>
  <ul>
    <li>Only for company hires. Owner-operators and contractors: none of this. Staffing: paid by the agency.</li>
    <li><b>Overtime:</b> No overtime / after 40, 44, 50 or 60 h per week; <b>1.5×</b>. Week Mon–Sun. Drivers' hours from the ELD. Admin may pick lower than the law, never higher.</li>
    <li><b>Vacation pay:</b> % of wages, never below the legal minimum (Ontario 4%, 6% from 5 yrs · federal 4/6/8%). Method: Accrue (pay when taken) or Pay every pay (needs written agreement). Unpaid vacation pay goes on the final pay.</li>
    <li><b>Source deductions:</b> CPP (+CPP2), EI, federal and provincial income tax; employer adds CPP match and EI × 1.4. Collected at hire: province, TD1 federal + provincial claims, CPP/EI exempt, extra tax.</li>
  </ul>
  <div class="formula">Overtime pay (hourly) = (hours in the week − threshold) × hourly rate × 1.5<br>
  Taxable pay = gross pay + overtime + vacation pay paid out this pay<br>
  CPP / EI / income tax = CRA T4127 formulas for the pay date's year and pay frequency (52 / 26 / 24 / 12 periods)<br>
  Rates and maximums come from a yearly rates table — never written into code</div>

  <h4>5 · Signed compensation agreement (§3F, TODO.md)</h4>
  <ul>
    <li>On final approval: a PDF of everything on this screen for that job is generated.</li>
    <li>Deductions start right away, even before he signs. Terms changed later → new PDF to sign; old ones kept.</li>
    <li>A link is sent to the hired person to <b>sign digitally</b>; the signed PDF is kept on the Person and with the locked application.</li>
    <li>It is the written authorization for deductions (employees) and the written agreement (owner-operators).</li>
    <li><b>Cash advances are not in the agreement:</b> the driver takes them on the fuel card, they arrive as fuel-card transactions and Payroll deducts them (Fuel + Payroll).</li>
  </ul>

  <h4>6 · Decision log — details live in the MD files</h4>
  <table>
    <tr><th>Decision (owner 2026-11-20)</th><th>Where</th></tr>
    <tr><td>Bill split into equal parts per pay, extra pay skipped (option C); A and B rejected</td><td>Payroll MASTER §3C</td></tr>
    <tr><td>No frequency per deduction line — deductions follow his pay frequency</td><td>Payroll MASTER §3C</td></tr>
    <tr><td>Insurance: monthly (default) or yearly, no quarterly; monthly whole amount on the last pay before the due day, or split; yearly spread; totals always exact</td><td>Payroll MASTER §3B row 4</td></tr>
    <tr><td>Insurance and escrow: amount + period it covers</td><td>Payroll MASTER §3B rows 4, 11</td></tr>
    <tr><td>Escrow for any kind of driver (company drivers too); switch No escrow / Escrow</td><td>Payroll MASTER §3B row 11 · §3E</td></tr>
    <tr><td>Escrow kept simple for now; balance returned on the final settlement</td><td>Payroll MASTER §3B row 11</td></tr>
    <tr><td>Owner-operator per mile has the same deductions as commission</td><td>Payroll MASTER §3B</td></tr>
    <tr><td>Pay too small: owner-operator carries forward; employee never beyond written authorization</td><td>Payroll MASTER §3C</td></tr>
    <tr><td>Weekly/biweekly payday picked from M–S (supersedes "always Friday"); first payday calculated; hold none/1/2 weeks, default 1 week</td><td>Payroll MASTER §3D</td></tr>
    <tr><td>Held pay always paid on the final settlement</td><td>Payroll MASTER §3D</td></tr>
    <tr><td>Overtime thresholds 40/44/50/60 h at 1.5×; vacation pay %; source deductions for employees</td><td>Payroll MASTER §3E</td></tr>
    <tr><td>All distances in miles</td><td>Payroll MASTER §3E</td></tr>
    <tr><td>Hire date and start date captured at hire; pay periods count from the start date</td><td>Payroll MASTER §3D</td></tr>
    <tr><td>Save never blocks; Approve checks everything required (hire and start date mandatory) and lists what is missing</td><td>Onboarding MASTER · Payroll MASTER §3D</td></tr>
    <tr><td>Holiday/weekend payday → business day before; mid-week start → that week's Monday</td><td>Payroll MASTER §3D</td></tr>
    <tr><td>Payday weekday: company setting for employees, per person for owner-operators; biweekly company cycle later</td><td>Payroll MASTER §3D · TODO.md</td></tr>
    <tr><td>Hold list (none/1/2 weeks) for every frequency</td><td>Payroll MASTER §3D</td></tr>
    <tr><td>Bills per month/quarter/year only; quarterly/yearly once on due date; part months only parts inside</td><td>Payroll MASTER §3C</td></tr>
    <tr><td>Deductions start before signature; changed terms → new PDF to sign</td><td>Payroll MASTER §3F</td></tr>
    <tr><td>Four employment kinds: Company, Owner-operator, Staffing, Contractor</td><td>Onboarding MASTER §1.9 · TODO.md</td></tr>
    <tr><td>Tolls, plates, IFTA: payer only at hiring; actual charges (tolls each pay, plates yearly, IFTA quarterly)</td><td>Payroll MASTER §3B rows 3, 7, 8</td></tr>
    <tr><td>IFTA: actual amount each quarter, deducted once after filing (confirmed)</td><td>Payroll MASTER §3B row 8</td></tr>
    <tr><td>Cash advances come through fuel-card transactions to Payroll — not in the hiring agreement</td><td>Payroll MASTER §3F · Fuel MASTER</td></tr>
    <tr><td>Miles are Google miles; method (city / ZIP-postal / address) is backend configuration</td><td>Payroll MASTER §3E</td></tr>
    <tr><td>Weekly: $375 × 4 per month, 5th pay $0 — yearly total exact</td><td>Payroll MASTER §3C</td></tr>
    <tr><td>New expense = new row in the expense-type list (name + how charged), created in company settings or right on this screen; no migration</td><td>Payroll MASTER §3G · TODO.md</td></tr>
    <tr><td>Every expense line needs a choice (Company / Owner-operator, No escrow / Escrow); nothing preselected; Approve refuses blanks (Approve check only)</td><td>Onboarding MASTER</td></tr>
    <tr><td>Agreement PDF + digital signature at hire</td><td>Payroll MASTER §3F · TODO.md</td></tr>
    <tr><td>Commission = company keeps X% of the customer rate (not the RC rate)</td><td>Payroll MASTER §3B row 1</td></tr>
    <tr><td>Fuel discount: one of four options</td><td>Fuel MASTER §3.C</td></tr>
  </table>

  <h4>7 · Later — not in this build</h4>
  <ul class="open">
    <li>Overtime for per-mile and salary employees; accessorials (detention, layover, stop pay) — Payroll module.</li>
    <li>Trailer rent terms — Fleet module.</li>
        <li>Company pay settings page (employee payday weekday, biweekly company cycle); employment kinds in code — TODO.md.</li>
  </ul>
</div>
<div class="mock">Mockup · only Step 5 works</div>

<script>
const DED = [
  {k:"park",  n:"Yard parking", kind:"month"},
  {k:"ins1",  n:"Insurance",    kind:"ins", per:"per month", mode:"once"},
  {k:"plates",n:"Plates",       kind:"actual", txt:"Actual yearly plate charge — deducted once, first pay after it is billed"},
  {k:"eld",   n:"ELD",          kind:"month"},
  {k:"escrow",n:"Escrow",       kind:"escrow"},
  {k:"ifta",  n:"IFTA",         kind:"actual", txt:"Actual IFTA each quarter — deducted once, first pay after it is known"},
  {k:"tolls", n:"Tolls",        kind:"actual", txt:"Actual tolls — deducted on his pay cycle"},
  {k:"fuel",  n:"Fuel",         kind:"fuel"},
];
const FREQS = ["Weekly","Biweekly","Semi-monthly","Monthly"];
const PERS  = ["per month","per quarter","per year"];
function sel(f, opts, ph, d, w){ return `<select data-f="${f}" style="${w||''}"><option value="">${ph}</option>` + opts.map(o=>`<option ${d[f]===o?'selected':''}>${o}</option>`).join("") + '</select>'; }
function inp(f, ph, d, w){ return `<div class="pre" style="${w||'flex:1'}"><span>$</span><input data-f="${f}" placeholder="${ph}" value="${d[f]||''}"></div>`; }

/* ===== Payroll MASTER §3C — recurring deduction schedule (owner decision 2026-11-20) =====
   Same frequency as the amount's period  -> take the amount as entered every pay.
   Amount per MONTH, taken more often      -> split into equal parts:
        Weekly 4 parts | Biweekly 2 parts | Semi-monthly 2 parts | Monthly 1 part
      one part per pay, in pay-date order; pays beyond that count in the month take $0.
   Month of a pay = its pay date. Cents: parts rounded down, remainder on the last part.
   Escrow: same rule, stops when the total to hold is reached.                          */
const INS_TYPES = ["Physical damage","Bobtail / non-trucking liability","Occupational accident","Cargo","Liability","Other"];
const PER_YEAR = {"Weekly":52,"Biweekly":26,"Semi-monthly":24,"Monthly":12};
/* Insurance — Payroll MASTER §3B row 4 (owner 2026-11-20):
   per month (default) + due day: whole amount ONCE a month on the last pay on or before the due day
     (paid in advance; biweekly = one pay $0, the other pay the full amount). Option: split across pays (§3C).
   per year: spread over every pay of the year — amount ÷ pays per year (52/26/24/12), cents on the last pay; year total exact.
   No quarterly insurance (owner 2026-11-20). Split is allowed as long as the monthly/yearly total comes out exact. */
function insSchedule(d){
  const c = Math.round(parseFloat(String(d.amt||"").replace(/,/g,""))*100);
  if (!c || !d.per) return "";
  const freq = state.freq; if (!freq) return '<div class="calc open">Pick the pay frequency above</div>';
  if (d.per==="per year"){
    const n = PER_YEAR[freq], part = Math.floor(c/n), last = c - part*(n-1);
    return `<div class="calc">= ${money(part)} every pay${last!==part?`, ${money(last)} on the last pay of the year`:""} · ${n} pays · year total ${money(c)}</div>`;
  }
  if (d.mode==="split") return schedule(Object.assign({}, d, {k:"x"}));
  if (!d.dueday) return '<div class="calc open">Pick the due day</div>';
  return `<div class="calc">= ${money(c)} once a month, on the last pay on or before day ${d.dueday} of the month · other pays $0 · year ${money(c*12)}</div>`;
}
/* Expense types — Payroll MASTER §3G (owner 2026-11-20): a new expense is DATA (a row in the company's
   expense-type list), never a new column. Each type = name + how it is charged, from a fixed list of
   behaviours already in code: monthly bill · insurance rule · escrow · actual charge. No migration per new type. */
const KIND_LABEL = {month:"Monthly bill", ins:"Insurance rule", escrow:"Escrow", actual:"Actual charge"};
const TYPES = [
  {n:"Insurance – Cargo", kind:"ins"}, {n:"Insurance – Physical damage", kind:"ins"},
  {n:"Insurance – Bobtail / non-trucking liability", kind:"ins"}, {n:"Insurance – Occupational accident", kind:"ins"},
  {n:"Phone", kind:"month"}];
function fillTypes(){
  document.getElementById("addType").innerHTML = '<option value="">Choose…</option>' +
    TYPES.map((t,i)=>`<option value="${i}">${t.n} — ${KIND_LABEL[t.kind]}</option>`).join("") + '<option value="new">+ New type…</option>';
}
let addSeq = 100;
const SAME = {"Weekly":"per week","Biweekly":"per 2 weeks","Semi-monthly":"per half month","Monthly":"per month"};
const PARTS = {"Weekly":4,"Biweekly":2,"Semi-monthly":2,"Monthly":1};
const EXTRA = {"Weekly":"5th weekly pay in a month: $0","Biweekly":"3rd biweekly pay in a month: $0 (twice a year)","Semi-monthly":"no extra pay","Monthly":"no extra pay"};
const money = c => "$" + (c/100).toLocaleString("en-CA",{minimumFractionDigits:2,maximumFractionDigits:2});
function schedule(d){
  const cents = Math.round(parseFloat(String(d.amt||"").replace(/,/g,""))*100);
  if (!cents || !d.per) return "";
  if (d.per==="per quarter" || d.per==="per year")
    return `<div class="calc">= ${money(cents)} once, on the first pay on or after the due date${d.due?" ("+d.due+")":" — enter the due date"}</div>`;
  const freq = state.freq;
  if (!freq) return '<div class="calc open">Pick the pay frequency above</div>';
  const n = PARTS[freq], part = Math.floor(cents/n), last = cents - part*(n-1);
  let line = (part===last ? `= ${money(part)} on ${n===1?"the first pay":"the first "+n+" pays"} of the month`
                          : `= ${money(part)} × ${n-1} + ${money(last)} on the last part`) + ` · ${EXTRA[freq]}`;
  if (d.k==="escrow" && d.total){
    const t = Math.round(parseFloat(String(d.total).replace(/,/g,""))*100);
    if (t) line += ` · stops at ${money(t)}`;
  }
  return `<div class="calc">${line}</div>`;
}
const FUEL_OPTS = [
  ["", "Choose fuel discount…"],
  ["retail","Pump / retail price — no discount passed"],
  ["full","Full provider discount passed"],
  ["fixed","Fixed discount per litre / gallon"],
  ["pct","Percentage of provider discount"],
];

function amountCell(d, who){
  if (who !== "oo") return `<span class="dim">${d.kind==='escrow'?'Nothing held':'Company cost'}</span>`;
  if (d.kind === "month") return `<div style="display:flex;gap:8px;max-width:480px">${inp("amt","1,500",d)}${sel("per",PERS,"per…",d,"width:130px")}${(d.per==="per quarter"||d.per==="per year")?`<input type="date" data-f="due" value="${d.due||""}" title="Due date" style="width:150px">`:""}</div>${schedule(d)}`;
  if (d.kind === "ins") {
    const due = d.per==="per month"
      ? `<select data-f="dueday" style="width:120px"><option value="">Due day…</option>${Array.from({length:31},(_,i)=>`<option ${d.dueday==i+1?"selected":""} value="${i+1}">Day ${i+1}</option>`).join("")}</select>`
      : `<input type="date" data-f="due" value="${d.due||""}" title="Due date" style="width:150px">`;
    const mode = d.per==="per month" ? sel("mode",["once","split"],"",d,"width:210px").replace('<option value=""></option>','').replace('>once<','>Once a month, pay before due<').replace('>split<','>Split across pays<') : "";
    return `<div style="display:flex;gap:8px;flex-wrap:wrap;max-width:560px">${inp("amt","1,500",d,"width:120px")}${sel("per",["per month","per year"],"per…",d,"width:130px")}${due}${mode}</div>${insSchedule(d)}`;
  }
  if (d.kind === "escrow") return `<div style="display:flex;gap:8px;max-width:440px">${inp("total","total to hold",d,"width:140px")}${inp("amt","400",d)}${sel("per",PERS,"per…",d,"width:140px")}</div>${schedule(d)}`;
  if (d.kind === "actual") return `<span class="dim">${d.txt} · no amount at hiring</span>`;
  return '<select class="js-fuel" style="max-width:320px">' + FUEL_OPTS.map(o=>`<option value="${o[0]}">${o[1]}</option>`).join("") + '</select>';
}
function renderDed(){
  const tb = document.getElementById("dedrows"); tb.innerHTML = "";
  DED.forEach(d=>{
    const who = d.who || "";
    const tr = document.createElement("tr");
    tr.innerHTML = `<td>${d.n}</td>
      <td><span class="who" data-k="${d.k}"><b data-w="co" class="${who==='co'?'on':''}">${d.kind==='escrow'?'No escrow':'Company'}</b><b data-w="oo" class="${who==='oo'?'on':''}">${d.kind==='escrow'?'Escrow':'Owner-operator'}</b></span></td>
      <td>${who ? amountCell(d, who) : '<span class="dim">—</span>'}</td>
`;
    tr.dataset.k = d.k;
    tb.appendChild(tr);
    if (d.k==="fuel" && who==="oo" && (d.fopt==="fixed" || d.fopt==="pct")){
      const s = document.createElement("tr"); s.className="sub";
      s.innerHTML = d.fopt==="fixed"
        ? `<td></td><td class="dim">Discount per</td><td><div style="display:flex;gap:8px;max-width:320px"><div class="pre" style="flex:1"><span>$</span><input placeholder="0.05"></div><select style="width:110px"><option>litre</option><option>gallon</option></select></div></td>`
        : `<td></td><td class="dim">Share of provider discount</td><td><div class="suf" style="max-width:220px"><input placeholder="50"><span>%</span></div></td>`;
      tb.appendChild(s);
    }
    if (d.k==="fuel" && who==="oo"){ const sel = tr.querySelector(".js-fuel"); sel.value = d.fopt||""; }
  });
}
document.addEventListener("click", e=>{
  if (e.target.classList.contains("js-addline")){ const b=document.getElementById("addbox"); b.hidden=!b.hidden; fillTypes(); return; }
  if (e.target.id==="addGo"){
    const v = document.getElementById("addType").value; let t;
    if (v==="new"){ const n=document.getElementById("newName").value.trim(), k=document.getElementById("newKind").value;
      if (!n||!k) return; t={n, kind:k}; TYPES.push(t); }
    else if (v!=="") t = TYPES[+v]; else return;
    DED.splice(DED.findIndex(x=>x.k==="ifta"), 0, {k:"x"+(addSeq++), n:t.n, kind:t.kind, txt:"Actual charge — deducted when it comes in", per: t.kind==="ins"?"per month":"", mode:"once", who:"oo"});
    document.getElementById("addbox").hidden = true; document.getElementById("newName").value=""; renderDed();
  }
});
document.addEventListener("change", e=>{ if (e.target.classList.contains("js-empesc")) document.querySelectorAll(".js-empesc-f").forEach(x=>x.hidden = e.target.value!=="yes"); });
document.addEventListener("change", e=>{ if (e.target.id==="addType") document.querySelectorAll(".js-newtype").forEach(x=>x.hidden = e.target.value!=="new"); });
document.getElementById("dedrows").addEventListener("click", e=>{
  if (e.target.classList.contains("js-addins")){ const i = DED.findIndex(x=>x.k==="ins1"); const n = DED.filter(x=>x.kind==="ins").length+1;
    DED.splice(i+n-1, 0, {k:"ins"+n, n:"Insurance", kind:"ins", per:"per month", mode:"once", who:"oo"}); renderDed(); return; }
  const b = e.target.closest(".who b"); if(!b) return;
  const d = DED.find(x=>x.k===b.parentElement.dataset.k); d.who = b.dataset.w; renderDed();
});
document.getElementById("dedrows").addEventListener("change", e=>{
  if (e.target.classList.contains("js-fuel")){ DED.find(x=>x.k==="fuel").fopt = e.target.value; renderDed(); return; }
  saveField(e);
});
document.getElementById("dedrows").addEventListener("input", saveField);
function saveField(e){
  const f = e.target.dataset.f, tr = e.target.closest("tr"); if(!f||!tr||!tr.dataset.k) return;
  const d = DED.find(x=>x.k===tr.dataset.k); d[f] = e.target.value;
  if (f==="per" || f==="mode") { renderDed(); return; }
  const old = tr.querySelector(".calc"); const html = d.kind==="ins" ? insSchedule(d) : schedule(d);  // insurance has its own rule (§3B row 4)
  const cell = e.target.closest("td").parentElement.children[2];
  if (old) old.remove(); if (html) cell.insertAdjacentHTML("beforeend", html);
}

const state = {hire:"", cpay:"", opay:"", freq:""};
function show(id, on){ document.getElementById(id).hidden = !on; }
function refresh(){
  show("s-company", state.hire==="company");
  show("c-mile", state.hire==="company" && state.cpay==="mile");
  show("c-hour", state.hire==="company" && state.cpay==="hour");
  show("c-salary", state.hire==="company" && state.cpay==="salary");
  show("s-emp", state.hire==="company" && !!state.cpay);
  show("s-oo", state.hire==="oo");
  show("o-mile", state.hire==="oo" && state.opay==="mile");
  show("o-comm", state.hire==="oo" && state.opay==="comm");
  show("s-ded", state.hire==="oo" && !!state.opay);  // per mile and commission: same deductions
  const other = state.hire==="staffing" || state.hire==="contractor";
  show("s-other", other);
  if (other) document.getElementById("otherTitle").textContent = state.hire==="staffing" ? "Staffing" : "Contractor";
  const paid = (state.hire==="company" && state.cpay) || (state.hire==="oo" && state.opay);
  show("saveRow", paid);
}
document.querySelectorAll(".chips").forEach(g=>{
  g.addEventListener("click", e=>{
    const c = e.target.closest(".chip"); if(!c) return;
    g.querySelectorAll(".chip").forEach(x=>x.classList.toggle("on", x===c));
    state[g.dataset.group] = c.dataset.v;
    if (g.dataset.group==="hire"){ state.cpay=""; state.opay="";
      document.querySelectorAll('[data-group="cpay"] .chip,[data-group="opay"] .chip').forEach(x=>x.classList.remove("on")); }
    refresh();
  });
});
/* ===== Payroll MASTER §3D — pay schedule, payday and hold (owner decision 2026-11-20) =====
   Weekly: payday weekday | Biweekly: weekday + first payday | Semi-monthly: two dates | Monthly: one date
   Hold (pay in arrears): No hold / 1 week / 2 weeks — DEFAULT 1 week (the only default here).
   A period is paid on the first payday after it ends + the hold. Held pay is always paid on the
   final settlement when someone leaves. Hold is not escrow.                                          */
const DAYS = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"];
const dates = () => Array.from({length:31},(_,i)=>i+1).map(n=>`<option>${n}</option>`).join("") + "<option>Last day</option>";
function payboxHTML(freq){
  if (!freq) return "";
  const f = (l,c)=>`<div class="f"><label>${l}</label>${c}</div>`;
  const hold = f("Hold (pay in arrears)", '<select class="js-hold"><option value="0">No hold</option><option value="1" selected>1 week</option><option value="2">2 weeks</option></select>');
  let html = "";
  if (freq==="Weekly" || freq==="Biweekly")
    html += (state.hire==="company"
       ? f("Payday (company setting)", '<div class="days js-days ro">' + ["M","T","W","T","F","S","S"].map((d,i)=>`<b data-d="${i+1}" class="${i===4?"on":""}">${d}</b>`).join("") + '</div>')
       : f("Payday", '<div class="days js-days">' + ["M","T","W","T","F","S","S"].map((d,i)=>`<b data-d="${i+1}">${d}</b>`).join("") + '</div>')) + hold + f("First payday", '<div class="js-first calc" style="margin-top:9px"></div>');
  if (freq==="Semi-monthly") html += f("First payday of month", `<select><option value="">Date…</option>${dates()}</select>`) + f("Second payday of month", `<select><option value="">Date…</option>${dates()}</select>`) + hold;
  if (freq==="Monthly") html += f("Payday", `<select><option value="">Date…</option>${dates()}</select>`) + hold;
  return `<div class="paybox">${html}</div>`;
}
/* Payday of a period = Friday of the period's last week + hold weeks. Weeks run Monday–Sunday. */
function firstPayday(box){
  const out = box.querySelector(".js-first"); if (!out) return;
  const v = document.querySelector(".js-start").value; if (!v){ out.textContent = "Enter the start date above"; return; }
  const on = box.querySelector(".js-days b.on"); if (!on){ out.textContent = "Pick the payday"; out.classList.add("open"); return; } out.classList.remove("open");
  const wd = +on.dataset.d;  // 1 = Monday … 7 = Sunday
  const weeks = state.freq==="Biweekly" ? 2 : 1, hold = +box.querySelector(".js-hold").value;
  const start = new Date(v+"T12:00:00"); start.setDate(start.getDate() - ((start.getDay()+6)%7));  // Monday of the start week
  const end = new Date(start); end.setDate(end.getDate() + weeks*7 - 1);
  const pay = new Date(end); pay.setDate(pay.getDate() - 7 + wd + hold*7);  // payday in the period's last week (Mon–Sun) + hold
  const fmt = d => d.toLocaleDateString("en-CA",{weekday:"short",month:"short",day:"numeric",year:"numeric"});
  const warn = "";
  if (pay.getDay()===0) pay.setDate(pay.getDate()-2); else if (pay.getDay()===6) pay.setDate(pay.getDate()-1);  // weekend → business day before (holidays: same rule, from a holiday list)
  out.textContent = `${fmt(pay)}${warn} · pays ${fmt(start)} – ${fmt(end)}`;
}
document.addEventListener("input", e=>{ const box=e.target.closest(".paybox"); if (box) firstPayday(box); });
document.addEventListener("click", e=>{ const b=e.target.closest(".js-days b"); if(!b || b.parentElement.classList.contains("ro")) return;
  b.parentElement.querySelectorAll("b").forEach(x=>x.classList.toggle("on", x===b)); firstPayday(b.closest(".paybox")); });
document.addEventListener("change", e=>{ if (e.target.classList.contains("js-start")) document.querySelectorAll(".paybox").forEach(firstPayday); });
document.addEventListener("change", e=>{ const box=e.target.closest(".paybox"); if (box) firstPayday(box); });
document.addEventListener("change", e=>{
  if (!e.target.classList.contains("js-payfreq")) return;
  state.freq = e.target.value;
  const box = e.target.closest(".grid").parentElement.querySelector(".js-paybox");
  if (box){ box.innerHTML = payboxHTML(state.freq); const pb = box.querySelector(".paybox"); if (pb) firstPayday(pb); }
  renderDed();
});
document.querySelectorAll(".js-empty").forEach(s=>s.addEventListener("change", ()=>{
  s.closest(".grid").querySelector(".js-emptyrate").hidden = s.value!=="paid";
}));
renderDed(); refresh();
</script>
</body>
</html>
</pasted_content id="d11c">

## Owner follow-up (2026-12-05, verbatim)

> what the fuck in demo you have section 4 twice you are not following the design

> yes

("yes" answers: renumber to 4, 5, 6 and then match the screen to the pasted design, keeping the current content.)

## Owner follow-up (2026-12-05, verbatim)

> ok mr gill application is stuck i cant do nothig

> ok segmented application move to people in new hire and it is not there

Fixed on foundation `be9f21ff`: Segmented sends draft-approved applications to People -> New hire. Owner browser check pending.

> here is the problem we are just moving the application from one screen to another not changing the desing they way combined work in onboarding it should behave the same in segmented in onboarding combined mode you approve and it shows comensation then a final approve and person is hired we are not checgin how application behave on segmented we move the whole thing to people there we do the step fr comensation exacly we do it in combined more do not change the desing I go to new hire in people and pick the rest from there right now on people side comensations desong it totally different

Done on foundation `804d0223`: New hire opens the same screen as Combined. Not changed: the old panels on a hired person's profile.

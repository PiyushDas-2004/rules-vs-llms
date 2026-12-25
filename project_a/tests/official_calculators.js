// How the answer key was read from the Income Tax Department's two public calculators.
// Neither has an API, so this is pasted into the browser console and types in one case at a time.
// The input strings come from `python project_a/tests/official_io.py export`, and a checksum on both
// sides proves nothing changed on the way (see official_io.py).

const sleep = ms => new Promise(r => setTimeout(r, ms));
const type = (el, v) => {
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(el, String(v));
  for (const t of ['input', 'keyup', 'change', 'blur']) el.dispatchEvent(new Event(t, { bubbles: true }));
};
const checksum = s => { let h = 7; for (const c of s) h = (h * 31 + c.charCodeAt(0)) % 1000000007; return h; };

// 1. HRA exemption: https://www.incometaxindia.gov.in/house-rent-allowance-calculator
//    Choose "Income-Tax Act, 1961" first. rows = [[basic, hra received, rent, metro 0/1], ...]
async function hra(rows) {
  const out = [];
  for (const [basic, received, rent, metro] of rows) {
    type(document.getElementById('basicSalary'), basic);
    type(document.getElementById('hraReceived'), received);
    type(document.getElementById('rentPaid'), rent);
    const box = document.getElementById('isMetro');
    if (box.checked !== !!metro) box.click();
    await sleep(150);
    out.push(document.getElementById('exemptedHra').value);
  }
  return out;
}

// 2. Tax: https://eportal.incometax.gov.in/iec/foservices/#/TaxCalc/calculator
//    Open "Advance Calculator", choose the 1961 Act and the assessment year, and open the salary,
//    house property and deduction details. salary = gross salary, less the HRA exemption in the old regime.
const panel = () => [...document.querySelectorAll('[role=tabpanel]')].find(x => x.offsetParent && x.innerText.includes('Details for Income'));
const read = (text, label) => { const m = text.slice(text.indexOf(label) + label.length).match(/-?\d[\d,]*(\.\d+)?/); return Number(m[0].replace(/,/g, '')); };
async function choose(label) {
  const b = [...panel().querySelectorAll('mat-button-toggle button, button[name]')].find(x => x.innerText.replace(/\s+/g, ' ').includes(label));
  if (b.getAttribute('aria-checked') !== 'true' && b.getAttribute('aria-pressed') !== 'true') { b.click(); await sleep(120); }
}
async function tax({ regime, age, salary, loan = 0, sec80c = 0, nps = 0, sec80d = 0 }) {
  await choose(regime === 'old' ? 'Old Tax Regime' : 'New Tax Regime');
  await choose(age >= 80 ? '80 and above' : age >= 60 ? 'Between 60' : 'Below 60');
  type([...panel().querySelectorAll('input[type=number]')].filter(e => e.offsetParent)[0], salary);
  for (const [id, v] of Object.entries({ iin_income8: loan, iin_deduction2: sec80c, iin_deduction5: nps, iin_deduction8: sec80d })) {
    const e = panel().querySelector('#' + id);
    if (e && e.offsetParent && !e.disabled) type(e, v);
  }
  await sleep(120);
  const t = panel().innerText;
  return { taxable: read(t, '\nTaxable Income'), slab_tax: read(t, 'Tax at Normal Rates'), rebate: read(t, 'Tax Rebate u/s 87A'),
           surcharge: read(t, 'Add: Surcharge'), cess: read(t, 'Education Cess'), total: read(t, 'Total Tax on Income') };
}

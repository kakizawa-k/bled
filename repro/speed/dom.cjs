const {JSDOM} = require("jsdom");
const [kind,source,inputs] = JSON.parse(require("fs").readFileSync(0,"utf8"));
const queries = inputs.map(input => {
    if (kind === "cell") {
        const document = new JSDOM(source).window.document;
        return () => {
            const cell = document.querySelector("table").rows[input[0]]?.cells[input[1]];
            return cell ? [cell.colSpan, cell.textContent] : null;
        };
    }
    const {window} = new JSDOM('<style>div {margin:'+input.base+'px}</style><style>'+source+'</style><div></div>');
    const el = window.document.querySelector("div");
    el.className = input.classes.join(" ");
    if (input.inline !== undefined) el.style.margin=input.inline+"px";
    return () => Number.parseFloat(window.getComputedStyle(el).marginLeft);
});
const samples = [];
for (let i=0; i<6; i++) {
    const begin = process.hrtime.bigint();
    const values = queries.map(q => q());
    samples.push([Number(process.hrtime.bigint()-begin), values]);
}
console.log(JSON.stringify(samples));

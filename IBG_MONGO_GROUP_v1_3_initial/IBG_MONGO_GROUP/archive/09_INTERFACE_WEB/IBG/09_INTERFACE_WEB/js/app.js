const state = {
    data: null,
    transactions: []
};


/* =========================
UTILITAIRES
========================= */

function formatNumber(value) {

    return new Intl.NumberFormat("fr-FR").format(
        Number(value || 0)
    );
}


function formatAmount(value) {

    return new Intl.NumberFormat("fr-FR", {
        maximumFractionDigits: 0
    }).format(
        Number(value || 0)
    ) + " FCFA";
}


function escapeHTML(value) {

    return String(value ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
}


/* =========================
CHARGEMENT DATA
========================= */

async function loadDashboard() {

    try {

        const response = await fetch(
            "data/dashboard.json"
        );

        if (!response.ok) {

            throw new Error(
                "Impossible de charger dashboard.json"
            );
        }

        const data = await response.json();

        state.data = data;

        state.transactions =
            Array.isArray(data.transactions)
                ? data.transactions
                : [];

        updateDashboard();

    } catch (error) {

        console.error(error);

        showDataError();
    }
}


/* =========================
UPDATE GLOBAL
========================= */

function updateDashboard() {

    const data = state.data;

    if (!data) return;


    /* KPI */

    setText(
        "totalTransactions",
        formatNumber(
            data.edges ?? data.transactionsCount ?? 0
        )
    );


    setText(
        "totalNodes",
        formatNumber(
            data.nodes ?? 0
        )
    );


    setText(
        "totalEdges",
        formatNumber(
            data.edges ?? 0
        )
    );


    setText(
        "totalAnomalies",
        formatNumber(
            data.anomalies ?? 0
        )
    );


    setText(
        "totalAmount",
        formatAmount(
            data.totalAmount ?? 0
        )
    );


    updateFlows();

    updateTopAccounts();

    updateTransactions();

    updateChart();

    updateNetworkLabels();
}


/* =========================
TEXT
========================= */

function setText(id, value) {

    const element =
        document.getElementById(id);

    if (element) {

        element.textContent = value;
    }
}


/* =========================
FLUX
========================= */

function updateFlows() {

    const flows =
        state.data.crossBorderFlows || {};


    const congo =
        flows.congo_to_cabinda || {};


    const cabinda =
        flows.cabinda_to_congo || {};


    setText(
        "congoToCabindaAmount",
        formatAmount(congo.amount || 0)
    );


    setText(
        "congoToCabindaCount",
        `${formatNumber(congo.transactions || 0)} transactions`
    );


    setText(
        "cabindaToCongoAmount",
        formatAmount(cabinda.amount || 0)
    );


    setText(
        "cabindaToCongoCount",
        `${formatNumber(cabinda.transactions || 0)} transactions`
    );


    setText(
        "crossCongoAmount",
        formatAmount(congo.amount || 0)
    );


    setText(
        "crossCongoCount",
        `${formatNumber(congo.transactions || 0)} transactions`
    );


    setText(
        "crossCabindaAmount",
        formatAmount(cabinda.amount || 0)
    );


    setText(
        "crossCabindaCount",
        `${formatNumber(cabinda.transactions || 0)} transactions`
    );


    const total =
        Number(congo.amount || 0) +
        Number(cabinda.amount || 0);


    let p1 = 50;
    let p2 = 50;


    if (total > 0) {

        p1 =
            Number(congo.amount || 0)
            / total * 100;

        p2 =
            Number(cabinda.amount || 0)
            / total * 100;
    }


    const bar1 =
        document.getElementById("flowBar1");

    const bar2 =
        document.getElementById("flowBar2");


    if (bar1) {

        bar1.style.width =
            `${Math.max(p1, 3)}%`;
    }


    if (bar2) {

        bar2.style.width =
            `${Math.max(p2, 3)}%`;
    }
}


/* =========================
TOP ACCOUNTS
========================= */

function updateTopAccounts() {

    const container =
        document.getElementById("topAccounts");

    if (!container) return;


    const accounts =
        Array.isArray(state.data.topAccounts)
            ? state.data.topAccounts
            : [];


    if (!accounts.length) {

        container.innerHTML = `
            <div class="loading">
                Aucune donnée disponible.
            </div>
        `;

        return;
    }


    container.innerHTML =
        accounts
            .slice(0, 5)
            .map((account, index) => {

                const name =
                    account.compte ||
                    account.account ||
                    account.id ||
                    account.node ||
                    "Compte";


                const value =
                    account.montant ||
                    account.amount ||
                    account.total ||
                    account.transactions ||
                    0;


                return `
                    <div class="account-row">

                        <div class="rank">
                            ${String(index + 1).padStart(2, "0")}
                        </div>

                        <div class="account-avatar">
                            ACC
                        </div>

                        <div class="account-info">

                            <strong>
                                ${escapeHTML(name)}
                            </strong>

                            <small>
                                Compte actif
                            </small>

                        </div>

                        <div class="account-value">
                            ${formatNumber(value)}
                        </div>

                    </div>
                `;

            })
            .join("");
}


/* =========================
TRANSACTIONS
========================= */

function updateTransactions() {

    renderTransactions(
        "transactionsTable",
        10
    );


    renderTransactions(
        "allTransactionsTable",
        null
    );
}


function renderTransactions(
    targetId,
    limit
) {

    const tbody =
        document.getElementById(targetId);

    if (!tbody) return;


    let transactions =
        [...state.transactions];


    if (limit) {

        transactions =
            transactions.slice(0, limit);
    }


    if (!transactions.length) {

        tbody.innerHTML = `
            <tr>
                <td
                    colspan="7"
                    class="loading"
                >
                    Aucune transaction disponible
                </td>
            </tr>
        `;

        return;
    }


    tbody.innerHTML =
        transactions
            .map(transaction => {

                const source =
                    transaction.compte_source ||
                    transaction.source ||
                    "—";


                const destination =
                    transaction.compte_dest ||
                    transaction.destination ||
                    "—";


                const amount =
                    transaction.montant ||
                    transaction.amount ||
                    0;


                const date =
                    transaction.date ||
                    "—";


                const countrySource =
                    transaction.pays_source ||
                    "—";


                const countryDest =
                    transaction.pays_dest ||
                    "—";


                const isCrossBorder =
                    countrySource !== countryDest;


                const flow =
                    countrySource.includes("Congo")
                    && countryDest.includes("Cabinda")
                        ? "Congo → Cabinda"
                        : countrySource.includes("Cabinda")
                        && countryDest.includes("Congo")
                            ? "Cabinda → Congo"
                            : "Interne";


                return `
                    <tr>

                        <td class="transaction-id">
                            ${escapeHTML(
                                transaction.id_transaction ||
                                transaction.id ||
                                "—"
                            )}
                        </td>

                        <td>
                            ${escapeHTML(source)}
                        </td>

                        <td>
                            ${escapeHTML(destination)}
                        </td>

                        <td>
                            ${formatAmount(amount)}
                        </td>

                        <td>
                            ${escapeHTML(date)}
                        </td>

                        ${
                            targetId === "transactionsTable"
                                ? `
                                    <td class="flow-tag">
                                        ${escapeHTML(flow)}
                                    </td>

                                    <td>
                                        <span class="status-tag">
                                            ${isCrossBorder ? "ANALYSÉ" : "NORMAL"}
                                        </span>
                                    </td>
                                `
                                : `
                                    <td>
                                        ${escapeHTML(countrySource)}
                                    </td>

                                    <td>
                                        ${escapeHTML(countryDest)}
                                    </td>
                                `
                        }

                    </tr>
                `;

            })
            .join("");
}


/* =========================
CHART
========================= */

function updateChart() {

    const svgLine =
        document.getElementById("chartLine");

    const svgFill =
        document.getElementById("chartFill");

    if (!svgLine || !svgFill) return;


    const transactions =
        state.transactions;


    let values =
        transactions.map(
            transaction =>
                Number(
                    transaction.montant ||
                    transaction.amount ||
                    0
                )
        );


    if (!values.length) {

        values = [20, 35, 30, 55, 45, 70, 60];
    }


    values =
        values.slice(-10);


    const max =
        Math.max(...values, 1);


    const width = 700;
    const height = 180;


    const points =
        values.map((value, index) => {

            const x =
                index *
                (width / Math.max(values.length - 1, 1));


            const y =
                height -
                (value / max) * 135 -
                10;


            return [x, y];

        });


    const line =
        points
            .map(
                ([x, y], index) =>
                    `${index === 0 ? "M" : "L"} ${x} ${y}`
            )
            .join(" ");


    const fill =
        `${line} L ${width} ${height} L 0 ${height} Z`;


    svgLine.setAttribute(
        "d",
        line
    );


    svgFill.setAttribute(
        "d",
        fill
    );
}


/* =========================
NETWORK
========================= */

function updateNetworkLabels() {

    const accounts =
        Array.isArray(state.data.topAccounts)
            ? state.data.topAccounts
            : [];


    const nodes =
        document.querySelectorAll(
            ".network-node"
        );


    accounts
        .slice(0, 5)
        .forEach((account, index) => {

            if (!nodes[index]) return;


            const name =
                account.compte ||
                account.account ||
                account.id ||
                account.node;


            if (name) {

                nodes[index].textContent =
                    String(name).slice(-3);
            }

        });
}


/* =========================
ERROR
========================= */

function showDataError() {

    const targets = [
        "totalTransactions",
        "totalNodes",
        "totalEdges",
        "totalAnomalies"
    ];


    targets.forEach(id => {

        setText(id, "ERR");
    });


    const table =
        document.getElementById(
            "transactionsTable"
        );


    if (table) {

        table.innerHTML = `
            <tr>
                <td
                    colspan="7"
                    class="loading"
                >
                    Impossible de charger
                    dashboard.json.
                    Vérifiez que Live Server est actif.
                </td>
            </tr>
        `;
    }
}


/* =========================
NAVIGATION
========================= */

function setupNavigation() {

    const navItems =
        document.querySelectorAll(
            ".nav-item"
        );


    const sections =
        document.querySelectorAll(
            ".page-section"
        );


    navItems.forEach(item => {

        item.addEventListener(
            "click",
            () => {

                const target =
                    item.dataset.section;


                navItems.forEach(
                    nav =>
                        nav.classList.remove(
                            "active"
                        )
                );


                item.classList.add(
                    "active"
                );


                sections.forEach(section => {

                    section.classList.remove(
                        "active"
                    );

                });


                const targetSection =
                    document.getElementById(
                        `${target}Section`
                    );


                if (targetSection) {

                    targetSection.classList.add(
                        "active"
                    );
                }


                updatePageTitle(target);
            }
        );
    });


    document
        .querySelectorAll(
            "[data-section-target]"
        )
        .forEach(button => {

            button.addEventListener(
                "click",
                () => {

                    const target =
                        button.dataset
                            .sectionTarget;


                    const nav =
                        document.querySelector(
                            `.nav-item[data-section="${target}"]`
                        );


                    if (nav) {

                        nav.click();
                    }
                }
            );

        });
}


/* =========================
PAGE TITLE
========================= */

function updatePageTitle(section) {

    const titles = {

        dashboard:
            "Dashboard",

        transactions:
            "Transactions",

        flux:
            "Flux transfrontaliers",

        network:
            "Analyse réseau",

        anomalies:
            "Anomalies",

        osint:
            "OSINT",

        siem:
            "SIEM"
    };


    setText(
        "pageTitle",
        titles[section] || "Dashboard"
    );
}


/* =========================
SEARCH
========================= */

function setupSearch() {

    const input =
        document.getElementById(
            "searchInput"
        );


    if (!input) return;


    input.addEventListener(
        "input",
        () => {

            const query =
                input.value
                    .toLowerCase()
                    .trim();


            const rows =
                document.querySelectorAll(
                    "#transactionsTable tr"
                );


            rows.forEach(row => {

                const text =
                    row.textContent
                        .toLowerCase();


                row.style.display =
                    !query ||
                    text.includes(query)
                        ? ""
                        : "none";
            });
        }
    );
}


/* =========================
INITIALISATION
========================= */

document.addEventListener(
    "DOMContentLoaded",
    () => {

        setupNavigation();

        setupSearch();

        loadDashboard();

    }
);
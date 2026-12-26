
function confirmDelete() {
    return confirm("Are you sure you want to delete this expense?");
}

document.addEventListener("DOMContentLoaded", function () {

    const searchInput = document.getElementById("expenseSearch");
    const expenseTable = document.getElementById("expenseTable");

    if (!searchInput || !expenseTable) {
        console.log("Search input or expense table not found");
        return;
    }

    searchInput.addEventListener("input", function () {

        const searchValue = searchInput.value.toLowerCase().trim();

        const rows = expenseTable.querySelectorAll("tbody tr");

        rows.forEach(function (row) {

            const rowText = row.textContent.toLowerCase();

            if (rowText.includes(searchValue)) {
                row.style.display = "";
            } else {
                row.style.display = "none";
            }

        });
    });

});

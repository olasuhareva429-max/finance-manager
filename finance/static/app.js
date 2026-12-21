"use strict";

document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
        if (!window.confirm(form.dataset.confirm)) {
            event.preventDefault();
        }
    });
});

const operation = document.querySelector("[data-operation-form]");

if (operation) {
    const kind = operation.elements.kind;
    const category = operation.elements.category_id;
    const destination = operation.elements.destination_id;

    function updateFields() {
        const isTransfer = kind.value === "transfer";
        category.closest("#category-field").hidden = isTransfer;
        category.disabled = isTransfer;
        category.required = !isTransfer;
        destination.closest("#destination-field").hidden = !isTransfer;
        destination.disabled = !isTransfer;
        destination.required = isTransfer;

        for (const option of category.options) {
            if (option.dataset.kind) {
                option.hidden = option.dataset.kind !== kind.value;
                option.disabled = option.hidden;
            }
        }
        if (category.selectedOptions[0]?.disabled) {
            category.value = "";
        }
    }

    kind.addEventListener("change", updateFields);
    updateFields();
}

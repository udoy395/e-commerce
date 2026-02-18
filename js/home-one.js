// Example: Dynamic hover effects or alerts
document.addEventListener("DOMContentLoaded", () => {
    const buttons = document.querySelectorAll(".card button");
    buttons.forEach(btn => {
        btn.addEventListener("click", () => {
            alert("Feature coming soon!");
        });
    });
});

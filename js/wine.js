// =======================
// Section Navigation Setup
// =======================

let counter1 = 0; // section index (0-based)
let counter2 = 1; // display number (1-based)
let bool = true;

// Only select main sections inside .wrapper (section 1-5)
const sections = document.querySelectorAll(".wrapper > section");
const progress = document.querySelector(".progress h2");
const circles = document.querySelectorAll(".circle");
const menu = document.querySelector(".menu");
const section1wrapper = document.querySelector(".section-1-wrapper");
const section5wrapper = document.querySelector(".section-5-wrapper");

// Header / buttons / progress elements
const navbar = document.querySelector(".navbar");
const leftBtn = document.querySelector(".left-btn");
const rightBtn = document.querySelector(".right-btn");
const progressWrapper = document.querySelector(".progress-wrapper");

// Menu section
const menuSection = document.querySelector(".menu1");

// =======================
// Initialize first section
// =======================
section1wrapper.style.transform = "scale(1)";

// =======================
// Progress Counter Update
// =======================
const progressCounter = () => {
    progress.textContent = `${counter2}/${sections.length}`;

    circles.forEach((circle) => {
        circle.style.backgroundColor = "transparent";
    });

    const activeCircle = document.querySelector(`.circle-${counter2}`);
    if (activeCircle) activeCircle.style.backgroundColor = "#ddd";
};

// =======================
// Handle boundaries and scaling
// =======================
const pageController = () => {
    bool = true;

    // Scroll past last section → loop to first
    if (counter1 >= sections.length) {
        sections.forEach((section) => {
            section.style.left = "0";
        });
        counter1 = 0;
        counter2 = 1;
        section1wrapper.style.transform = "scale(1)";
        section5wrapper.style.transform = "scale(1.5)";
        progressCounter();
        bool = false;
    }

    // Scroll before first section → loop to last
    if (counter1 < 0) {
        sections.forEach((section, idx) => {
            if (idx === sections.length - 1) return; // keep last section
            section.style.left = "-100vw";
        });
        counter1 = sections.length - 1;
        counter2 = sections.length;
        section1wrapper.style.transform = "scale(1.5)";
        section5wrapper.style.transform = "scale(1)";
        progressCounter();
        bool = false;
    }

    progressCounter();
    return bool;
};

// =======================
// Scroll with mouse wheel
// =======================
window.addEventListener("wheel", (e) => {
    const deltaY = e.deltaY > 0;

    if (deltaY) {
        counter1++;
        counter2++;
    } else {
        counter1--;
        counter2--;
    }

    pageController();
    progressCounter();

    if (bool) {
        const currentSection = document.querySelector(`.section-${deltaY ? counter1 : counter2}`);
        const currentWrapper = document.querySelector(`.section-${deltaY ? counter1 : counter2}-wrapper`);
        const nextWrapper = document.querySelector(`.section-${deltaY ? counter1 + 1 : counter2 + 1}-wrapper`);

        if (currentSection) currentSection.style.left = deltaY ? "-100vw" : "0";
        if (currentWrapper) currentWrapper.style.transform = `scale(${deltaY ? "1.5" : "1"})`;
        if (nextWrapper) nextWrapper.style.transform = `scale(${deltaY ? "1" : "1.5"})`;
    }
});

// =======================
// Left arrow button
// =======================
leftBtn.addEventListener("click", () => {
    counter1--;
    counter2--;
    pageController();

    const currentSection = document.querySelector(`.section-${counter2}`);
    if (currentSection) currentSection.style.left = "0";

    if (bool) {
        const currentWrapper = document.querySelector(`.section-${counter2}-wrapper`);
        const nextWrapper = document.querySelector(`.section-${counter2 + 1}-wrapper`);
        if (currentWrapper) currentWrapper.style.transform = "scale(1)";
        if (nextWrapper) nextWrapper.style.transform = "scale(1.5)";
    }
});

// =======================
// Right arrow button
// =======================
rightBtn.addEventListener("click", () => {
    counter1++;
    counter2++;
    pageController();

    const currentSection = document.querySelector(`.section-${counter1}`);
    if (currentSection) currentSection.style.left = "-100vw";

    if (bool) {
        const currentWrapper = document.querySelector(`.section-${counter2}-wrapper`);
        const nextWrapper = document.querySelector(`.section-${counter1}-wrapper`);
        if (currentWrapper) currentWrapper.style.transform = "scale(1)";
        if (nextWrapper) nextWrapper.style.transform = "scale(1.5)";
    }
});

// =======================
// Hover effect on grapes image (section 3 only)
// =======================
const grapesImg = document.querySelector(".grapes-img");
if (grapesImg) {
    grapesImg.addEventListener("mouseover", () => {
        const wrapper = document.querySelector(".section-3-wrapper");
        if (wrapper) wrapper.style.opacity = ".5";
    });

    grapesImg.addEventListener("mouseout", () => {
        const wrapper = document.querySelector(".section-3-wrapper");
        if (wrapper) wrapper.style.opacity = "1";
    });
}

// =======================
// Menu toggle
// =======================
if (menu) {
    menu.addEventListener("click", () => {
        if (navbar) navbar.classList.toggle("change");
    });
}

// =======================
// Hide header, arrows, progress in menu1
// =======================
const toggleHeaderVisibility = () => {
    if (!menuSection) return;

    const scrollY = window.scrollY || window.pageYOffset;
    const menuTop = menuSection.offsetTop;

    if (scrollY >= menuTop) {
        navbar.style.display = "none";
        leftBtn.style.display = "none";
        rightBtn.style.display = "none";
        progressWrapper.style.display = "none";
    } else {
        navbar.style.display = "flex";
        leftBtn.style.display = "block";
        rightBtn.style.display = "block";
        progressWrapper.style.display = "block";
    }
};

window.addEventListener("scroll", toggleHeaderVisibility);
toggleHeaderVisibility(); // initial check
// =======================
// Header/Buttons visibility
// =======================
const updateHeaderVisibility = () => {
    // Only show header, arrows, progress when a main section (1-5) is active
    const activeSection = document.querySelector(`.section-${counter2}`);
    if (!activeSection) return;

    const isMenu = activeSection.closest(".menu1") !== null;

    if (isMenu) {
        navbar.style.display = "none";
        leftBtn.style.display = "none";
        rightBtn.style.display = "none";
        progressWrapper.style.display = "none";
    } else {
        navbar.style.display = "flex";
        leftBtn.style.display = "block";
        rightBtn.style.display = "block";
        progressWrapper.style.display = "block";
    }
};

// Call this every time the active section changes
window.addEventListener("wheel", () => updateHeaderVisibility());
leftBtn.addEventListener("click", () => updateHeaderVisibility());
rightBtn.addEventListener("click", () => updateHeaderVisibility());

// Initial check
updateHeaderVisibility();

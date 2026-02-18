document.addEventListener('DOMContentLoaded', function() {

    const menuItems = [
        { name: "Hot Mocha Latte", category: "beverages", price: 480, originalPrice: 600, image: "w1.jpg", description: "Rich espresso with steamed milk and chocolate", rating: 4.8, size: "12oz", calories: 250, badge: "hot" },
        { name: "Salted Caramel Macchiato", category: "beverages", price: 520, originalPrice: 650, image: "w5.webp", description: "Espresso with caramel syrup and sea salt foam", rating: 4.9, size: "16oz", calories: 320, badge: "premium" },
        { name: "Iced Mocha", category: "beverages", price: 450, originalPrice: 550, image: "w7.webp", description: "Chilled espresso with chocolate and ice", rating: 4.6, size: "16oz", calories: 280, badge: "cold" },
        { name: "Iced Americano", category: "beverages", price: 380, originalPrice: 450, image: "w5.webp", description: "Bold espresso shots over ice with water", rating: 4.2, size: "16oz", calories: 15, badge: "cold" },
        { name: "Cold Brew Coffee", category: "beverages", price: 420, originalPrice: 520, image: "wine1.jpg", description: "Smooth, cold-extracted coffee concentrate", rating: 4.5, size: "16oz", calories: 25, badge: "cold" },
        { name: "Chocolate Chip Cookie", category: "snacks", price: 180, originalPrice: 220, image: "w1.jpg", description: "Freshly baked with premium chocolate chips", rating: 4.7, size: "80g", calories: 340, badge: "fresh" },
        { name: "Doughnuts", category: "snacks", price: 160, originalPrice: 200, image: "wine3.jpg", description: "Classic glazed doughnuts made fresh daily", rating: 4.4, size: "70g", calories: 280, badge: "fresh" },
        { name: "Grilled Chicken Sandwich", category: "fooditems", price: 680, originalPrice: 850, image: "wine1.jpg", description: "Tender grilled chicken with fresh vegetables", rating: 4.8, size: "250g", calories: 420, badge: "hot" },
        { name: "Black Forest Cake", category: "fooditems", price: 320, originalPrice: 400, image: "w7.webp", description: "Rich chocolate cake with cherries and cream", rating: 4.9, size: "120g", calories: 450, badge: "premium" }
    ];

    let currentCategory = 'all';
    let displayedItems = 6;
    const itemsPerLoad = 6;

    const menuGrid = document.getElementById('menu-grid');
    const categoryTabs = document.querySelectorAll('.category-tab');
    const loadMoreBtn = document.getElementById('load-more-btn');

    function getFilteredItems() {
        return menuItems
            .filter(item => currentCategory === 'all' || item.category === currentCategory);
    }

    function generateStars(rating) {
        let full = Math.floor(rating);
        let half = rating % 1 ? 1 : 0;
        let empty = 5 - full - half;
        return '<i class="fas fa-star"></i>'.repeat(full) +
            '<i class="fas fa-star-half-alt"></i>'.repeat(half) +
            '<i class="far fa-star"></i>'.repeat(empty);
    }

    function renderMenuItems() {
        const filtered = getFilteredItems();
        const itemsToShow = filtered.slice(0, displayedItems);

        menuGrid.innerHTML = itemsToShow.map(item => {
            const discount = Math.round((item.originalPrice - item.price) / item.originalPrice * 100);
            const badgeClass = item.badge === 'premium' ? 'premium' : item.badge === 'cold' ? 'cold' : '';
            const badgeIcon = item.badge === 'premium' ? 'fas fa-crown' :
                item.badge === 'cold' ? 'fas fa-snowflake' :
                    item.badge === 'hot' ? 'fas fa-fire' : 'fas fa-cookie-bite';

            return `
                <div class="menu-item" data-category="${item.category}">
                    <div class="item-image">
                        <img src="images/${item.image}" alt="${item.name}">
                        <div class="item-badge ${badgeClass}">
                            <i class="${badgeIcon}"></i>
                            <span>${item.badge.charAt(0).toUpperCase() + item.badge.slice(1)}</span>
                        </div>
                        <div class="item-overlay">
                            <button class="quick-view-btn" data-item='${JSON.stringify(item)}'>
                                <i class="fas fa-eye"></i>
                            </button>
                            <button class="favorite-btn">
                                <i class="far fa-heart"></i>
                            </button>
                        </div>
                    </div>
                    <div class="item-content">
                        <div class="item-rating">
                            ${generateStars(item.rating)}
                            <span class="rating-text">(${item.rating})</span>
                        </div>
                        <h3 class="item-name">${item.name}</h3>
                        <p class="item-description">${item.description}</p>
                        <div class="item-details">
                            <span class="item-size"><i class="fas fa-coffee"></i> ${item.size}</span>
                            <span class="item-calories"><i class="fas fa-fire"></i> ${item.calories} cal</span>
                        </div>
                        <div class="item-footer">
                            <div class="price-section">
                                <span class="current-price">Rs ${item.price}</span>
                                <span class="original-price">Rs ${item.originalPrice}</span>
                                <span class="discount">${discount}% OFF</span>
                            </div>
                            <button class="add-to-cart-btn" data-item="${item.name}" data-price="${item.price}" data-image="${item.image}">
                                <i class="fas fa-shopping-cart"></i>
                                <span>Add to Cart</span>
                            </button>
                        </div>
                    </div>
                </div>
            `;
        }).join('');

        loadMoreBtn.style.display = displayedItems >= filtered.length ? 'none' : 'inline-flex';
    }

    categoryTabs.forEach(tab => {
        tab.addEventListener('click', function() {
            categoryTabs.forEach(t => t.classList.remove('active'));
            this.classList.add('active');
            currentCategory = this.dataset.category;
            displayedItems = itemsPerLoad;
            renderMenuItems();
        });
    });

    loadMoreBtn.addEventListener('click', function() {
        displayedItems += itemsPerLoad;
        renderMenuItems();
    });

    renderMenuItems();
});

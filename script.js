
document.addEventListener("DOMContentLoaded", function () {

    // Display dominant colour
    document.querySelectorAll(".color-box").forEach(function(box) {
        box.style.backgroundColor = box.dataset.color;
    });

    // Matching colour names and their HEX values
    const colourMap = {
        "White": "#FFFFFF",
        "Navy Blue": "#000080",
        "Black": "#000000",
        "Cream": "#FFFDD0",
        "Beige": "#F5F5DC"
    };

    // Display matching colour boxes
    document.querySelectorAll(".color-swatch").forEach(function(box) {

        const colourName = box.dataset.colorName;
        const hexValue = colourMap[colourName];

        if (hexValue) {
            box.style.backgroundColor = hexValue;
        }

    });

});

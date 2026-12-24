// Pictures in an answer are taken out of the text and shown in the left panel.

function isRealImageUrl(url) {
  if (!url) return false;
  if (url.startsWith("/downloads/")) return true;
  try {
    const parsed = new URL(url, window.location.origin);
    if (!/^https?:$/.test(parsed.protocol) && parsed.origin !== window.location.origin) return false;
  } catch {
    return false;
  }
  return /\.(png|jpe?g|gif|webp|svg)(\?.*)?$/i.test(url);
}

// Returns the text without the ![alt](url) pictures, and the list of pictures.
function extractImages(text) {
  const images = [];
  const cleanedText = text
    .replace(/!\[([^\]]*)\]\(([^)]+)\)/g, (match, alt, url) => {
      if (!isRealImageUrl(url)) return match;
      images.push({ alt, url });
      return "";
    })
    .trim();
  return { cleanedText, images };
}

function addImageToPanel(alt, url) {
  const panelBody = document.getElementById("image-panel-body");
  const empty = panelBody.querySelector(".image-panel__empty");
  if (empty) empty.remove();

  const item = document.createElement("div");
  item.className = "image-panel__item";
  const img = document.createElement("img");
  img.src = url;
  img.alt = alt;
  item.appendChild(img);
  if (alt) {
    const caption = document.createElement("p");
    caption.className = "image-panel__caption";
    caption.textContent = alt;
    item.appendChild(caption);
  }
  panelBody.appendChild(item);
  panelBody.scrollTop = panelBody.scrollHeight;
  expandImagePanel(); // a new picture is exactly when the panel should open
}

function resetImagePanel() {
  document.getElementById("image-panel-body").innerHTML = '<p class="image-panel__empty">No images yet.</p>';
  collapseImagePanel();
}

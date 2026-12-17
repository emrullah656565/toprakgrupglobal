const token = new URLSearchParams(location.hash.slice(1)).get("token");
history.replaceState(null, "", location.pathname + location.search);
document.querySelector('input[name="token"]').value = token || "";

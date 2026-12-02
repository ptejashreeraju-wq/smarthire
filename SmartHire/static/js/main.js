document.addEventListener("DOMContentLoaded", () => {
  const fileInput = document.getElementById("resume-file");
  const fileName = document.getElementById("file-name");
  if (fileInput && fileName) {
    fileInput.addEventListener("change", () => {
      fileName.textContent = fileInput.files.length ? fileInput.files[0].name : "No file selected";
    });
  }
});

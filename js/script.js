const video = document.getElementById("video");
const canvas = document.getElementById("canvas");
const attendanceList = document.getElementById("attendance-list");
const context = canvas.getContext("2d");
const recognizedNames = new Set();

// Start video directly since face recognition is handled on the backend
startVideo();

async function startVideo() {
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ video: {} });
    video.srcObject = stream;
    video.play(); // Ensure video starts playing
  } catch (err) {
    console.error("Error accessing webcam:", err);
  }
}

video.addEventListener("loadedmetadata", () => {
  // Set canvas size to match video
  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;

  // Send a frame to the backend every 2 seconds
  setInterval(sendFrame, 2000);
});

async function sendFrame() {
  if (video.paused || video.ended) {
    return;
  }

  // 1. Capture frame from video
  context.drawImage(video, 0, 0, canvas.width, canvas.height);

  // 2. Convert frame to a byte array (Blob)
  canvas.toBlob(async (blob) => {
    if (!blob) {
      console.error("Failed to create blob from canvas");
      return;
    }

    // Convert Blob to ArrayBuffer
    const buffer = await blob.arrayBuffer();
    // Convert ArrayBuffer to a simple array of bytes
    const byteArray = Array.from(new Uint8Array(buffer));

    // 3. Send frame to backend
    try {
      const response = await fetch("/recognize", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ image: byteArray }),
      });

      if (!response.ok) {
        throw new Error(`Server error: ${response.statusText}`);
      }

      const data = await response.json();

      // 4. Process results and draw
      handleRecognitionResults(data.faces);
    } catch (err) {
      console.error("Error sending frame to backend:", err);
    }
  }, "image/jpeg"); // Send as JPEG for efficiency
}

function handleRecognitionResults(faces) {
  // Clear previous drawings
  context.clearRect(0, 0, canvas.width, canvas.height);

  faces.forEach((face) => {
    const { name, location, marked } = face;
    const [y1, x2, y2, x1] = location;

    // Draw bounding box
    context.strokeStyle = marked ? "green" : "blue";
    context.lineWidth = 2;
    context.strokeRect(x1, y1, x2 - x1, y2 - y1);

    // Draw label
    context.fillStyle = marked ? "green" : "blue";
    context.font = "18px Arial";
    context.fillText(name, x1, y1 > 20 ? y1 - 5 : y1 + 20);

    // Add to attendance list if newly marked
    if (marked && !recognizedNames.has(name)) {
      recognizedNames.add(name);
      const li = document.createElement("li");
      li.className = "marked";
      li.textContent = `${name} - Marked Present`;
      attendanceList.appendChild(li);
    }
  });
}

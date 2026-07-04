const VisionMark = (() => {
    const showToast = (message, type = "success") => {
        const stack = document.querySelector(".flash-stack") || document.body.appendChild(Object.assign(document.createElement("div"), { className: "flash-stack" }));
        const toast = document.createElement("div");
        toast.className = `flash flash-${type}`;
        toast.textContent = message;
        stack.appendChild(toast);
        window.setTimeout(() => toast.remove(), 3500);
    };

    const syncCanvas = (video, canvas) => {
        const width = video.videoWidth || video.clientWidth || 640;
        const height = video.videoHeight || video.clientHeight || 480;
        canvas.width = width;
        canvas.height = height;
    };

    const startCamera = async (video, overlay) => {
        try {
            const stream = await navigator.mediaDevices.getUserMedia({
                video: { facingMode: "user", width: { ideal: 1280 }, height: { ideal: 720 } },
                audio: false
            });
            video.srcObject = stream;
            await video.play();
            if (overlay) {
                syncCanvas(video, overlay);
                overlay.getContext("2d").clearRect(0, 0, overlay.width, overlay.height);
            }
            return { success: true, stream };
        } catch (error) {
            return {
                success: false,
                message: error?.message || "Browser camera access was blocked."
            };
        }
    };

    const stopCamera = (video, overlay) => {
        const stream = video.srcObject;
        if (stream) {
            stream.getTracks().forEach((track) => track.stop());
        }
        video.srcObject = null;
        if (overlay) {
            const context = overlay.getContext("2d");
            context.clearRect(0, 0, overlay.width, overlay.height);
        }
    };

    const captureSingleFrame = (video) => {
        const canvas = document.createElement("canvas");
        canvas.width = video.videoWidth || 640;
        canvas.height = video.videoHeight || 480;
        const context = canvas.getContext("2d");
        context.drawImage(video, 0, 0, canvas.width, canvas.height);
        return canvas.toDataURL("image/jpeg", 0.92);
    };

    const captureFrames = async (video, count, intervalMs, progressNode) => {
        const frames = [];
        for (let index = 0; index < count; index += 1) {
            frames.push(captureSingleFrame(video));
            if (progressNode) {
                progressNode.textContent = `Captured ${index + 1} of ${count} frames`;
            }
            // eslint-disable-next-line no-await-in-loop
            await new Promise((resolve) => setTimeout(resolve, intervalMs));
        }
        return frames;
    };

    const postJSON = async (url, payload) => {
        try {
            const response = await fetch(url, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });

            let data = {};
            try {
                data = await response.json();
            } catch (error) {
                data = {
                    success: false,
                    message: "Server returned an invalid response."
                };
            }

            if (!response.ok) {
                return { success: false, ...data };
            }
            return data;
        } catch (error) {
            return {
                success: false,
                message: error?.message || "Network error while contacting the server."
            };
        }
    };

    const drawDetections = (canvas, video, detections) => {
        syncCanvas(video, canvas);
        const context = canvas.getContext("2d");
        context.clearRect(0, 0, canvas.width, canvas.height);

        detections.forEach((detection) => {
            const matched = Boolean(detection.matched);
            context.strokeStyle = matched ? "#4ade80" : "#f87171";
            context.lineWidth = 3;
            context.strokeRect(detection.x, detection.y, detection.w, detection.h);

            const label = matched
                ? `${detection.label || "Recognized"} (${detection.confidence ?? ""})`
                : (detection.label || "face not recognised");
            context.fillStyle = matched ? "#4ade80" : "#f87171";
            context.font = "16px sans-serif";
            context.fillText(label, detection.x, Math.max(20, detection.y - 10));
        });
    };

    return {
        showToast,
        startCamera,
        stopCamera,
        captureFrames,
        captureSingleFrame,
        postJSON,
        drawDetections
    };
})();

window.VisionMark = VisionMark;

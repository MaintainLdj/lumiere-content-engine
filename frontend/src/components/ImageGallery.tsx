import { PhotoProvider, PhotoView } from "react-photo-view";
import "react-photo-view/dist/react-photo-view.css";

interface ImageGalleryProps {
  urls: string[];
  /** 缩略图列数，默认 2 */
  columns?: number;
}

/** 图片网格 + 点击放大（react-photo-view） */
export function ImageGallery({ urls, columns = 2 }: ImageGalleryProps) {
  if (!urls || urls.length === 0) {
    return <div className="text-brand-text-muted text-sm">（无图片）</div>;
  }

  return (
    <PhotoProvider>
      <div
        className="grid gap-3"
        style={{ gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))` }}
      >
        {urls.map((url, i) => (
          <PhotoView key={i} src={url}>
            <div className="aspect-[4/5] rounded-card overflow-hidden bg-brand-bg cursor-pointer shadow-soft transition-transform hover:scale-[1.02]">
              <img
                src={url}
                alt={`配图 ${i + 1}`}
                className="w-full h-full object-cover"
                loading="lazy"
                onError={(e) => {
                  // 图片加载失败时显示占位
                  (e.currentTarget as HTMLImageElement).style.display = "none";
                }}
              />
            </div>
          </PhotoView>
        ))}
      </div>
    </PhotoProvider>
  );
}

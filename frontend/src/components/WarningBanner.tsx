interface WarningBannerProps {
  message: string;
}

export function WarningBanner({ message }: WarningBannerProps) {
  return (
    <div className="warning-banner" role="status">
      <span className="warning-banner__label">Assumption:</span>
      {message}
    </div>
  );
}

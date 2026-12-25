import {
  TemporaryPasswordDialog as SharedTemporaryPasswordDialog,
  type TemporaryPasswordDialogProps as SharedProps,
} from "@/components/security/TemporaryPasswordDialog";

export interface TemporaryPasswordDialogProps {
  open: boolean;
  ownerName: string;
  ownerEmail: string;
  temporaryPassword: string;
  rescueExpiresAt?: string | null;
  onClose: () => void;
}

/** 向下相容包裝：沿用共用 components/security/TemporaryPasswordDialog（對齊 01_03 §前端目錄結構）。 */
export function TemporaryPasswordDialog({
  open,
  ownerName,
  ownerEmail,
  temporaryPassword,
  rescueExpiresAt,
  onClose,
}: TemporaryPasswordDialogProps) {
  const sharedProps: SharedProps = {
    open,
    targetName: ownerName,
    targetEmail: ownerEmail,
    temporaryPassword,
    rescueExpiresAt,
    onClose,
  };
  return <SharedTemporaryPasswordDialog {...sharedProps} />;
}

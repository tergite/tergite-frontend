import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import {
  currentUserQuery,
  getMyData,
  setExcludedFromStatistics,
} from "@/lib/api/auth";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { useCallback, useState } from "react";
import { DeleteAccountDialog } from "./delete-account-dialog";

export function YourData() {
  const queryClient = useQueryClient();
  const { data: user } = useQuery(currentUserQuery);
  const [isDownloading, setIsDownloading] = useState(false);

  const exclusion = useMutation({
    mutationFn: setExcludedFromStatistics,
    onSuccess: (data) =>
      queryClient.setQueryData(currentUserQuery.queryKey, data),
    throwOnError: true,
  });

  const handleDownload = useCallback(async () => {
    setIsDownloading(true);
    try {
      saveFile(await getMyData(), "my-data.json");
    } finally {
      setIsDownloading(false);
    }
  }, []);

  if (!user) {
    return null;
  }

  return (
    <div className="grid gap-6">
      <div className="flex items-start gap-3">
        <div className="mr-auto grid gap-1">
          <Label htmlFor="exclude-from-statistics" className="font-normal">
            Leave me out of usage statistics
          </Label>
          <p className="text-sm text-muted-foreground">
            Your jobs are still counted, without naming you or your project.
          </p>
        </div>
        <Switch
          id="exclude-from-statistics"
          data-cy-exclude-from-statistics
          checked={user.is_excluded_from_statistics ?? false}
          disabled={exclusion.isPending}
          onCheckedChange={(isOn) => exclusion.mutate(isOn)}
        />
      </div>

      <div className="flex items-start gap-3">
        <div className="mr-auto grid gap-1">
          <p className="text-sm">Download my data</p>
          <p className="text-sm text-muted-foreground">
            Everything this service holds about you, as JSON.
          </p>
        </div>
        <Button
          variant="outline"
          data-cy-download-my-data
          disabled={isDownloading}
          onClick={handleDownload}
        >
          <Download className="mr-2 h-4 w-4" />
          Download
        </Button>
      </div>

      <div className="flex items-start gap-3">
        <div className="mr-auto grid gap-1">
          <p className="text-sm">Delete my account</p>
          <p className="text-sm text-muted-foreground">
            Erases your account and what this service holds about you. It cannot
            be undone.
          </p>
        </div>
        <DeleteAccountDialog email={user.email} />
      </div>
    </div>
  );
}

/** Offers the blob to the browser to save under the file name */
function saveFile(blob: Blob, fileName: string) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = fileName;
  link.click();
  URL.revokeObjectURL(url);
}

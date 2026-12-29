# M3b Linux 隔離試験（2026-12-29）

5630c48からの方式変更。既存Docker DesktopのLinux VMでcgroup v2とPID名前空間を利用できるため採用。macOS 27.2.1 arm64側がビルド、監督、受信検証、回収を担当。解析はLinuxのみ。値は試験条件で製品既定値ではない。旧App Sandbox資料は履歴として保存。

## 再現と由来

- Docker Desktop desktop-linux、Docker CLI/Engine 29.10.2、7.0.14-linuxkit arm64、8 CPU、VM報告メモリ8215052288 bytes。既存Docker Official Ubuntu 24.04、ubuntu@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09、ローカルID sha256:9860cf4d9df523bc28d20ac1778710600b23f212bd45a6b0412bfc18609f66ab。各ライセンスは /usr/share/doc/*/copyright。
- [Temurin Linux aarch64 JDK 17.0.21.1+2](https://github.com/adoptium/temurin17-binaries/releases/download/jdk-17.0.21.1%2B2/OpenJDK17U-jdk_aarch64_linux_hotspot_17.0.21.1_2.tar.gz) を work/linux/jdk.tar.gz に置く。Adoptium API照合 SHA256 1d808f4b558e9de63d8ba3ead21ffc8b9de204894eff3c19d52c1480aa17cc58、GPLv2 + Classpath Exception等（legal/）。
- macOS側はm2a.mdのwork/m2、project/maven-lock.tsvとM1のwork/m1env（Python 3.15.3、jsonschema 4.26.0）。sbt 1.10.11、Scala 3.3.6、Alloy dist 6.2.0（同梱SAT4J 2.3.1）。python3 project/trial.py で依存確認、clean Test/compile、Linux用限定コンテキストのビルド、境界試験、回帰、障害試験を順次実施。tests/linux/runtime.sha256（SHA256 92897ccf22e2fa0c70304c9b7d6df70d815f2fef0f954205c0bd842115f5c4f1）で114ファイルを両側照合。再ビルド時はイメージIDを毎回記録する。今回 sha256:420bd2c2c1913367a11d9e69400152fc461918c3d0b2b2069204bcd6d72cfaf8。

## 接続前の専用試験と再試験

先に python3 -u tests/linux/boundary.py をAlloyなしで実行（sha256:f1a50a3ae16032f386434bb2f42b7d8d8a1a210282311d9f7ef9c54b30cf7041）。全項目成功後にコアを接続。以下は同じBoundary.javaをワーカーイメージでも実行した値。

- [資源制限](https://docs.docker.com/engine/containers/resource_constraints/) は96 MiB、追加swapなし、Xmx32m。ヒープ外160 MiB確保試行でOOMKilled、137。CPU 50000/100000、1.5秒負荷で743975µs、throttle 15回。
- MB-02/04 はPID上限32（スレッド込み）で生成拒否、別セッションのsleepをtopで9件観測。3秒期限で137、約3.18秒。親がコンテナを停止し[PID名前空間](https://man7.org/linux/man-pages/man7/pid_namespaces.7.html)の終了、PID 0、削除を確認。異常終了73後も回収、次回tmpfsに残留なし。外側にLinux timeout 30秒も設定。
- UID/GID 65534、cap全削除、no-new-privileges、読み取り専用、ホスト共有なし、作業用/tmpは32 MiB tmpfs。shadow直接・遡行・symlink読み取り、/var/tmp書込み拒否、ホストホームと管理socketなし。[noneネットワーク](https://docs.docker.com/engine/network/drivers/none/)でloopbackのみ、192.0.2.1:443接続不可。
- 1024 bytes出力を1023で制限、1024/1025で受理、連続出力も打切り。stderrとDockerログを保存せず、親の環境canaryと診断用秘密の非露出を試験。
- MB-03 は固定ベース、JDK、実行物照合後の同一イメージIDで起動。未認定ID・ネットワーク設定読戻し改変を拒否。macOSのビルド環境、リポジトリ、Docker管理者とVMは信頼対象。署名による第三者認証、ホスト全体のメモリ・ディスク制限、管理デーモン停止や親突然死時の回収は未実証。イメージとビルドキャッシュは残る。

## 実ワーカー（AC-09、AC-11隔離部分、INV-09/10）

通常384 MiB、Xmx160m、PID上限96。M2 XML・意味検証とM3a回帰PASS。run 15、check 22で終端、上限2でsat/case_limit、初回UNSAT 2種は空data。順序やIDのOS間固定を要求しない。親は実行別識別子、入力、連番、各解のXML・JSON、正本と意味を検査。信頼済み固定ワーカーが探索事実の根拠であり、任意コードの正しさを証明する仕組みではない。

- 実列挙中の期限短縮で137、検証済み2件をpartialDataに保持（件数は可変）。128 MiBでヒープ外負荷注入により実OOMKilled 137、8192 bytes超過、停止注入、異常終了73はいずれも検証済み1件のみ。成功扱いなし。
- 破断した正常応答、2件目改変、ワーカー契約違反77は全件破棄。UNSAT確定後の76はunsat/error。未検証結果を補完しない。
- 固定入力限定。独立監査は別記。M3cは承認待ち。

## 初回監査後の変更

- ML-01/04。上記初回の76はプロセス原因をExitに保持し、既知UNSATの完了証拠が欠けるため unsat/error/CONTRACT_VIOLATION（全件破棄）。期限はTIMEOUTを優先。OOMKilledは内部memory、sat/error/WORKER_FAILEDとして扱い独自コードを公開しない。
- ML-02。固定試験の終端はrun 15、check 22、unsat/valid 0のみ受理。他のモードの未知の終端は拒否。ラベル・項順・証人を含む同一内容の再送は契約違反として全件拒否。形状による同一視や出力の間引きは行わない。2件目複製と2件での偽終端を回帰試験に追加。
- ML-03。core 0、nofile 128のsoft/hard設定も起動前照合。欠落を注入し拒否確認。
- ML-05。初回監査で親SIGKILL時の終了済みコンテナとattachクライアントの残留を確認。通常の親監督下での回収と区別する。異なる実行の誤削除を避けるためラベルだけで一括削除しない。独立監視と所有確認による回収は残課題。

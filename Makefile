IMAGE        := my-tweet-app:demo
IMAGE_SECURE := my-tweet-app:secure

.PHONY: help build build-secure scan-fs scan-config scan-image scan-grype scan-grype-secure scan-all clean

help:
	@echo "Security demo -- targets:"
	@echo "  make build           Build the (intentionally vulnerable) image"
	@echo "  make build-secure    Build the hardened image"
	@echo "  make scan-fs         trivy filesystem scan (secrets + misconfig + vulns)"
	@echo "  make scan-config     trivy IaC scan (Dockerfile + k8s manifests)"
	@echo "  make scan-image      trivy image scan (OS + Python deps)"
	@echo "  make scan-grype      grype image scan (compare with trivy)"
	@echo "  make scan-grype-secure  grype on the hardened image"
	@echo "  make scan-all        Run every scan in sequence"
	@echo "  make clean           Remove built images"

build:
	docker build -t $(IMAGE) .

build-secure:
	docker build -f Dockerfile.secure -t $(IMAGE_SECURE) .

scan-fs:
	trivy fs --scanners vuln,secret,misconfig .

scan-config:
	trivy config .

scan-image: build
	trivy image $(IMAGE)

scan-image-secure: build-secure
	trivy image $(IMAGE_SECURE)

scan-grype: build
	grype $(IMAGE)

scan-grype-secure: build-secure
	grype $(IMAGE_SECURE)

scan-all: scan-fs scan-config scan-image scan-grype

clean:
	-docker rmi $(IMAGE) $(IMAGE_SECURE)

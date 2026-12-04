import os
import shutil

from conan import ConanFile
from conan.errors import ConanInvalidConfiguration
from conan.tools.build import check_min_cppstd
from conan.tools.cmake import CMake, CMakeDeps, CMakeToolchain, cmake_layout
from conan.tools.files import copy, rmdir
from conan.tools.scm import Git

required_conan_version = ">=2.1"


class Re2Conan(ConanFile):
    name = "re2"
    version = "20251105.1"
    description = "Fast, safe, thread-friendly regular expression library"
    topics = ("regex",)
    url = "https://github.com/conan-io/conan-center-index"
    homepage = "https://github.com/google/re2"
    license = "BSD-3-Clause"
    exports = "LICENSE"

    package_type = "library"
    settings = "os", "arch", "compiler", "build_type"
    options = {
        "shared": [True, False],
        "fPIC": [True, False],
        "with_icu": [True, False],
    }
    default_options = {
        "shared": False,
        "fPIC": True,
        "with_icu": False,
    }
    extension_properties = {"compatibility_cppstd": False}

    def export_sources(self):
        repository_root = os.path.join(self.recipe_folder, "..")
        # Tracked build inputs exclude generated build trees and local checkout state.
        index_entries = Git(self, folder=repository_root).run(
            "ls-files --cached -s -z -- CMakeLists.txt LICENSE re2.pc.in re2Config.cmake.in "
            '":(glob)re2/*.cc" ":(glob)re2/*.h" '
            "util/rune.cc util/strutil.cc util/strutil.h util/utf.h"
        )
        for entry in filter(None, index_entries.split("\0")):
            metadata, path = entry.split("\t", 1)
            if metadata.startswith("160000 "):
                continue
            destination = os.path.join(self.export_sources_folder, path)
            os.makedirs(os.path.dirname(destination), exist_ok=True)
            shutil.copy2(os.path.join(repository_root, path), destination, follow_symlinks=False)

    def config_options(self):
        if self.settings.os == "Windows":
            del self.options.fPIC

    def configure(self):
        self.settings.compiler.cppstd = (
            "gnu17" if "gnu17" in self.settings.compiler.cppstd.possible_values() else "17"
        )
        if self.options.shared:
            self.options.rm_safe("fPIC")

    def layout(self):
        cmake_layout(self)

    def requirements(self):
        if self.options.with_icu:
            self.requires("icu/73.2")
        # full_mode includes the recipe revision as well as the dependency package ID.
        self.requires(
            "abseil/20250512.1.1", transitive_headers=True, package_id_mode="full_mode",
        )

    def validate(self):
        check_min_cppstd(self, 17)
        abseil_cppstd = self.dependencies.host["abseil"].info.settings.compiler.cppstd
        if abseil_cppstd != self.settings.compiler.cppstd:
            raise ConanInvalidConfiguration(
                "re2 and abseil must be built with the same compiler.cppstd setting"
            )

    def generate(self):
        toolchain = CMakeToolchain(self)
        toolchain.variables["RE2_BUILD_TESTING"] = False
        toolchain.variables["RE2_USE_ICU"] = bool(self.options.with_icu)
        toolchain.generate()
        dependencies = CMakeDeps(self)
        dependencies.generate()

    def build(self):
        cmake = CMake(self)
        cmake.configure()
        cmake.build()

    def package(self):
        copy(
            self, "LICENSE", src=self.source_folder,
            dst=os.path.join(self.package_folder, "licenses"),
        )
        cmake = CMake(self)
        cmake.install()
        rmdir(self, os.path.join(self.package_folder, "lib", "cmake"))
        rmdir(self, os.path.join(self.package_folder, "lib", "pkgconfig"))

    def package_info(self):
        self.cpp_info.set_property("cmake_file_name", "re2")
        self.cpp_info.set_property("cmake_target_name", "re2::re2")
        self.cpp_info.set_property("pkg_config_name", "re2")
        self.cpp_info.libs = ["re2"]
        if self.settings.os in ["Linux", "FreeBSD"]:
            self.cpp_info.system_libs = ["m", "pthread"]

package com.apex.health;

import io.swagger.v3.oas.annotations.OpenAPIDefinition;
import io.swagger.v3.oas.annotations.info.Contact;
import io.swagger.v3.oas.annotations.info.Info;
import io.swagger.v3.oas.annotations.info.License;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.annotation.EnableScheduling;

@SpringBootApplication
@EnableCaching
@EnableAsync
@EnableScheduling
@OpenAPIDefinition(
    info = @Info(
        title = "APEX Health AI Platform API",
        version = "0.1.0",
        description = "Enterprise REST API for the APEX High-Altitude Health AI Platform. " +
                      "Provides endpoints for patient management, federated learning, " +
                      "multi-omics analysis, and real-time health monitoring.",
        contact = @Contact(name = "APEX Research Team", email = "research@apex-health.ai"),
        license = @License(name = "MIT", url = "https://opensource.org/licenses/MIT")
    )
)
public class ApexHealthApplication {
    public static void main(String[] args) {
        SpringApplication.run(ApexHealthApplication.class, args);
    }
}

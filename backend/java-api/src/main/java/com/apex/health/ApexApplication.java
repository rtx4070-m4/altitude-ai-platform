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

/**
 * APEX Health AI Platform — Java Enterprise API
 *
 * FHIR R4-compliant REST API for patient data management,
 * cohort analytics, and clinical decision support integration.
 */
@SpringBootApplication
@EnableCaching
@EnableAsync
@EnableScheduling
@OpenAPIDefinition(info = @Info(
    title       = "APEX Health AI — Enterprise API",
    version     = "1.0.0",
    description = "FHIR R4-compliant enterprise API for patient data, cohort management, and clinical analytics",
    contact     = @Contact(name = "APEX Research Team", email = "research@apex-health.ai"),
    license     = @License(name = "MIT")
))
public class ApexApplication {

    public static void main(String[] args) {
        SpringApplication.run(ApexApplication.class, args);
    }
}
